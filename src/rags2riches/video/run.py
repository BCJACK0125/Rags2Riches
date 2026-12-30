"""Daily video pipeline: storyboard -> narration -> voice-over (Kaggle kernel)
-> render (this machine) -> GitHub Release + YouTube -> email.

python -m rags2riches video --date 2026-10-16 [--force] [--no-speech] [--no-narration]
Failures here never touch the report, the funds or the daily email.
"""

import base64
import io
import json
import logging
import os
import re
import shutil
import subprocess
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from rags2riches import kaggle_kernels
from rags2riches.paths import CACHE, REPORTS, ROOT, load_config
from rags2riches.video import storyboard as sbmod
from rags2riches.video import youtube
from rags2riches.video.render import render, thumbnail
from rags2riches.video.timeline import chapters
from rags2riches.video.tts_text import speak

log = logging.getLogger(__name__)
KERNEL = ROOT / "kaggle" / "video_kernel.py"


def build_lines(sb: dict) -> list[dict]:
    lines = []
    for si, scene in enumerate(sb["scenes"]):
        for li, ln in enumerate(scene["lines"]):
            lines.append({"id": f"{scene['id']}/{li}", "scene": scene["id"], "speaker": ln["speaker"],
                          "spoken": speak(ln["text"]), "file": f"{si:02d}_{li:02d}.wav"})
    return lines


def payload(lines: list[dict], voices: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("lines.json", json.dumps(lines, ensure_ascii=False))
        z.writestr("voices.json", json.dumps(voices, ensure_ascii=False))
    return buf.getvalue()


def run_kernel(code: str, cfg: dict, tag: str, gpu: bool) -> Path | None:
    """Push the kernel on each accelerator in turn; returns the downloaded output folder."""
    k = cfg["kaggle"]
    for accel in (k["accelerators"] if gpu else [None]):
        slug = f"{k['slug']}-{tag}" + (f"-{accel[-4:].lower()}" if accel else "-cpu")
        try:
            kid = kaggle_kernels.push(CACHE / "kaggle_video" / slug, slug, code, gpu=gpu, internet=True,
                                      accelerator=accel or "NvidiaTeslaT4")
        except RuntimeError as e:
            log.warning("push failed: %s", e)
            continue
        st = kaggle_kernels.wait(kid, k["timeout_minutes"], queue_minutes=k["queue_minutes"])
        dest = CACHE / "video_out" / slug
        if st in ("complete", "error"):
            shutil.rmtree(dest, ignore_errors=True)
            try:
                kaggle_kernels.output(kid, dest)
            except RuntimeError as e:
                log.warning("%s", e)
                continue
            if (dest / "audio.json").exists():
                return dest
            log.warning("kernel %s ended as %s without a voice-over; report: %s", kid, st,
                        (dest / "report.json").read_text(encoding="utf-8")[:500] if (dest / "report.json").exists() else "none")
        else:
            kaggle_kernels.delete(kid)
    return None


def _gh(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["gh", *args], capture_output=True, text=True, timeout=600)


def publish_release(session: str, mp4: Path, notes: str, keep_days: int) -> str | None:
    """One release per day; the video is an asset, never committed to the repo."""
    if shutil.which("gh") is None or not os.getenv("GH_TOKEN"):
        log.warning("gh CLI or GH_TOKEN missing; video stays in %s", mp4)
        return None
    tag = f"video-{session}"
    _gh("release", "delete", tag, "--yes", "--cleanup-tag")
    marks = mp4.with_name("audio.json")       # clip lengths, for the chapters of a later upload
    r = _gh("release", "create", tag, str(mp4), *([str(marks)] if marks.exists() else []), "--title", f"每日影片 {session}", "--notes", notes)
    if r.returncode:
        log.warning("release failed: %s", r.stderr[-300:])
        return None
    url = r.stdout.strip().splitlines()[-1]
    cutoff = (date.today() - timedelta(days=keep_days)).isoformat()
    listing = _gh("release", "list", "--limit", "100", "--json", "tagName").stdout or "[]"
    for item in json.loads(listing):
        t = item["tagName"]
        if t.startswith("video-") and t[6:] < cutoff:
            _gh("release", "delete", t, "--yes", "--cleanup-tag")
    return url


def publish_youtube(session: str, sb: dict, folder: Path, speech_ok: bool, cfg: dict, reupload: bool = False) -> dict:
    """{"url", ...} or {"note": why there is no upload}. Never raises: the release and the email go out regardless."""
    yt, day = cfg.get("youtube") or {}, REPORTS / session / "video"
    before = youtube.saved(day)
    if not yt.get("enabled"):
        return {"note": "未啟用"}
    if before and not reupload:
        return {**before, "note": "這一天已經上傳過，沿用原本的影片"}
    if not youtube.configured():
        return {"note": "還沒有設定 YouTube 授權（docs/YOUTUBE_SETUP.md）"}
    if not speech_ok and not yt.get("upload_without_speech"):
        return {"note": "這支影片的旁白不完整，沒有上傳"}
    audio = folder / "audio.json"
    marks = chapters(sb, json.loads(audio.read_text(encoding="utf-8")) if audio.exists() else None)
    try:
        info = youtube.upload(folder / "daily.mp4", youtube.metadata(sb, marks, yt), folder / "thumbnail.jpg")
    except Exception as e:
        log.warning("youtube upload failed: %s", e)
        return {"note": f"上傳失敗：{e}"}
    youtube.save(day, info)     # committed with the storyboard, so a rerun does not upload twice
    log.info("youtube: %s (%s)", info["url"], info["privacy"])
    return info


def write_index(session: str, sb: dict, report: dict, url: str | None, narration: dict | None, yt: dict) -> None:
    d = REPORTS / session / "video"
    d.mkdir(parents=True, exist_ok=True)
    src = {r["scene"]: r["source"] for r in (narration or {}).get("reports", [])}
    parts = [f"# 每日影片 {session}", "", f"- 標題：{sb['headline']}", f"- YouTube：{yt.get('url') or '—'}"
             + (f"（{yt['note']}）" if yt.get("note") else ""), f"- 影片檔：{url or '（未發佈）'}",
             f"- 值得做的原因：{'、'.join(sb['significant']['reasons']) or '手動指定'}",
             "- 旁白：" + ("、".join(f"{k}={v}" for k, v in src.items()) or "範本"),
             f"- 語音檢查：{json.dumps(report, ensure_ascii=False) if 'speech_ok' in report else '無語音'}",
             "", "旁白為 AI 合成語音；僅供研究與紙上交易，不構成投資建議。"]
    (d / "index.md").write_text("\n".join(parts) + "\n", encoding="utf-8")


def upload_existing(session: str, reupload: bool = False) -> dict:
    """Put the released video of a day on YouTube with a new thumbnail; no narration, voice-over or render."""
    cfg, day, folder = load_config("video"), REPORTS / session / "video", CACHE / "video_out" / f"{session}-upload"
    result = {"session": session, "status": "failed"}
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    r = _gh("release", "download", f"video-{session}", "--dir", str(folder), "--pattern", "daily.mp4", "--pattern", "audio.json")
    if r.returncode or not (folder / "daily.mp4").exists():
        log.error("no released video for %s: %s", session, r.stderr[-300:])
        return result
    sb = json.loads((day / "storyboard.json").read_text(encoding="utf-8"))
    index = (day / "index.md").read_text(encoding="utf-8")
    thumbnail(sb, folder, ROOT / "video")
    yt = publish_youtube(session, sb, folder, '"speech_ok": true' in index, cfg, reupload)
    result["youtube"] = yt
    if not yt.get("url"):
        log.error("not uploaded: %s", yt.get("note"))
        return result
    (day / "index.md").write_text(re.sub(r"(?m)^- YouTube：.*$", lambda _: f"- YouTube：{yt['url']}", index), encoding="utf-8")
    result["status"] = "done"
    return result


def run(session: str, force: bool = False, speech: bool = True, use_narration: bool = True,
        send_email: bool = True, renarrate: bool = False, reupload: bool = False) -> dict:
    cfg = load_config("video")
    result = {"session": session, "status": "skipped"}
    if not cfg["enabled"]:
        return result
    sb = sbmod.build(session)
    if cfg["only_significant_days"] and not sb["significant"]["flag"] and not force:
        log.info("%s: nothing notable (%s); no video", session, "no trigger")
        return result
    out = REPORTS / session / "video"
    if (out / "index.md").exists() and not force:
        result["status"] = "exists"
        return result

    narration = None
    done_before = out / "storyboard.json"
    old = json.loads(done_before.read_text(encoding="utf-8")) if done_before.exists() else {}
    if use_narration and not renarrate and old.get("narration") and old.get("version") == sbmod.VERSION:
        sb = old   # keep the paid-for narration on a rerun
        narration = sb["narration"]
        log.info("reusing the existing narrated storyboard")
    elif use_narration:
        try:
            from rags2riches.video.narrate import narrate
            sb, _ = narrate(sb, cfg["narration"]["budget_usd"])
            narration = sb.get("narration")
        except Exception as e:   # template narration is always available
            log.warning("narration failed, using the template: %s", e)
    out.mkdir(parents=True, exist_ok=True)
    (out / "storyboard.json").write_text(json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")

    lines = build_lines(sb)
    voice = None
    if speech:
        pl = base64.b64encode(payload(lines, cfg["voices"])).decode()
        code = KERNEL.read_text(encoding="utf-8").replace('"__PAYLOAD__"', f'"{pl}"')
        # when the GPU queue does not move, a CPU kernel makes the same voices more slowly
        voice = run_kernel(code, cfg, "gpu", gpu=True) or run_kernel(code, cfg, "voice", gpu=False)
        result["silent"] = voice is None     # a silent video is better than none
    folder = CACHE / "video_out" / session
    shutil.rmtree(folder, ignore_errors=True)
    try:
        stages = render(sb, voice, folder, ROOT / "video", cfg["render"]["timeout_minutes"])
    except Exception as e:
        log.error("render failed: %s", e)
        result["status"] = "failed"
        return result

    report = {}
    if voice is not None:
        shutil.copy(voice / "audio.json", folder / "audio.json")     # chapter marks need the clip lengths
        if (voice / "report.json").exists():
            report = json.loads((voice / "report.json").read_text(encoding="utf-8"))
    report.setdefault("stages", {}).update(stages)
    mp4 = folder / "daily.mp4"
    notes = (f"{session} 每日影片。旁白為 AI 合成語音；僅供研究與紙上交易，不構成投資建議。\n\n"
             f"值得做的原因：{'、'.join(sb['significant']['reasons']) or '手動指定'}")
    url = publish_release(session, mp4, notes, cfg["release"]["keep_days"])
    yt = publish_youtube(session, sb, folder, bool(report.get("speech_ok")), cfg, reupload)
    write_index(session, sb, report, url, narration, yt)
    result.update(status="done", url=url, youtube=yt.get("url"), report=report)
    if send_email:
        from rags2riches.notify.email import send_markdown
        send_markdown(f"[Rags2Riches] 今日影片 {session}",
                      f"# {sb['headline']}\n\n"
                      + (f"[在 YouTube 觀看]({yt['url']})\n\n" if yt.get("url") else "")
                      + (f"YouTube：{yt['note']}\n\n" if yt.get("note") else "")
                      + (f"[下載影片檔]({url})\n\n" if url else "影片檔的 Release 發佈失敗，請查看 Actions 紀錄。\n\n") +
                      f"值得做的原因：{'、'.join(sb['significant']['reasons']) or '手動指定'}\n\n"
                      "旁白為 AI 合成語音；僅供研究與紙上交易，不構成投資建議。")
    return result
