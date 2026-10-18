"""Daily video pipeline: storyboard -> narration -> Kaggle kernel (speech + render) -> GitHub Release -> email.

python -m rags2riches video --date 2026-10-16 [--force] [--no-speech] [--no-narration]
Failures here never touch the report, the funds or the daily email.
"""

import base64
import io
import json
import logging
import os
import shutil
import subprocess
import zipfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from rags2riches import kaggle_kernels
from rags2riches.paths import CACHE, REPORTS, ROOT, load_config
from rags2riches.video import storyboard as sbmod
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


def payload(sb: dict, lines: list[dict], voices: dict, video_dir: Path) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in video_dir.rglob("*"):
            rel = p.relative_to(video_dir)
            if p.is_dir() or rel.parts[0] in ("node_modules", "out", ".git"):
                continue
            z.write(p, f"video/{rel.as_posix()}")
        z.writestr("lines.json", json.dumps(lines, ensure_ascii=False))
        z.writestr("voices.json", json.dumps(voices, ensure_ascii=False))
        z.writestr("props.json", json.dumps({"storyboard": sb, "audio": None}, ensure_ascii=False))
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
            if (dest / "daily.mp4").exists():
                return dest
            log.warning("kernel %s ended as %s without a video; report: %s", kid, st,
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
    r = _gh("release", "create", tag, str(mp4), "--title", f"每日影片 {session}", "--notes", notes)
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


def write_index(session: str, sb: dict, report: dict | None, url: str | None, narration: dict | None) -> None:
    d = REPORTS / session / "video"
    d.mkdir(parents=True, exist_ok=True)
    src = {r["scene"]: r["source"] for r in (narration or {}).get("reports", [])}
    parts = [f"# 每日影片 {session}", "", f"- 影片：{url or '（未發佈）'}",
             f"- 值得做的原因：{'、'.join(sb['significant']['reasons']) or '手動指定'}",
             "- 旁白：" + ("、".join(f"{k}={v}" for k, v in src.items()) or "範本"),
             f"- 語音檢查：{json.dumps(report, ensure_ascii=False) if report else '無語音'}",
             "", "旁白為 AI 合成語音；僅供研究與紙上交易，不構成投資建議。"]
    (d / "index.md").write_text("\n".join(parts) + "\n", encoding="utf-8")


def run(session: str, force: bool = False, speech: bool = True, use_narration: bool = True,
        send_email: bool = True, renarrate: bool = False) -> dict:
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
    if use_narration and not renarrate and done_before.exists() and json.loads(done_before.read_text(encoding="utf-8")).get("narration"):
        sb = json.loads(done_before.read_text(encoding="utf-8"))   # keep yesterday's paid-for narration on a rerun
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
    video_dir = ROOT / "video"
    pl = base64.b64encode(payload(sb, lines, cfg["voices"], video_dir)).decode()
    code = KERNEL.read_text(encoding="utf-8").replace('"__PAYLOAD__"', f'"{pl}"')
    folder = run_kernel(code.replace('"__RENDER__" == "1"', "True").replace('"__SPEECH__" == "1"', str(speech)),
                        cfg, "gpu" if speech else "cpu", gpu=speech)
    if folder is None and speech:   # no GPU anywhere: a silent video is better than none
        folder = run_kernel(code.replace('"__RENDER__" == "1"', "True").replace('"__SPEECH__" == "1"', "False"),
                            cfg, "silent", gpu=False)
        result["silent"] = True
    if folder is None:
        result["status"] = "failed"
        return result

    report = json.loads((folder / "report.json").read_text(encoding="utf-8")) if (folder / "report.json").exists() else None
    mp4 = folder / "daily.mp4"
    notes = (f"{session} 每日影片。旁白為 AI 合成語音；僅供研究與紙上交易，不構成投資建議。\n\n"
             f"值得做的原因：{'、'.join(sb['significant']['reasons']) or '手動指定'}")
    url = publish_release(session, mp4, notes, cfg["release"]["keep_days"])
    write_index(session, sb, report, url, narration)
    result.update(status="done", url=url, report=report)
    if send_email:
        from rags2riches.notify.email import send_markdown
        send_markdown(f"[Rags2Riches] 今日影片 {session}",
                      f"# 今日影片 {session}\n\n{('[觀看／下載影片](' + url + ')') if url else '影片已產生，但 Release 發佈失敗，請查看 Actions 紀錄。'}\n\n"
                      f"值得做的原因：{'、'.join(sb['significant']['reasons']) or '手動指定'}\n\n"
                      "旁白為 AI 合成語音；僅供研究與紙上交易，不構成投資建議。")
    return result
