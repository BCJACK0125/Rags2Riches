"""Upload the daily video to YouTube (Data API v3, resumable upload). Setup: docs/YOUTUBE_SETUP.md.

Only the upload permission is used: this code can add videos, not read, change or delete anything on the channel.
"""

import json
import logging
import os
import re
import time
from pathlib import Path

import requests

log = logging.getLogger(__name__)
SCOPE = "https://www.googleapis.com/auth/youtube.upload"
TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
THUMB_URL = "https://www.googleapis.com/upload/youtube/v3/thumbnails/set"
ENV = ("YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN")
CHUNK = 8 * 1024 * 1024     # must be a multiple of 256 KiB
DISCLAIMER = "本影片由程式自動產生，旁白為 AI 合成語音。內容為研究與紙上交易實驗，不構成投資建議。"


class YouTubeError(RuntimeError):
    pass


def configured() -> bool:
    return all(os.getenv(k) for k in ENV)


def _reason(r: requests.Response) -> str:
    try:
        e = r.json().get("error")
    except ValueError:
        return f"HTTP {r.status_code}"
    if isinstance(e, dict):
        reasons = ",".join(x.get("reason", "") for x in e.get("errors") or [])
        return f"HTTP {r.status_code} {reasons} {str(e.get('message', ''))[:200]}"
    return f"HTTP {r.status_code} {e}"


def access_token() -> str:
    r = requests.post(TOKEN_URL, timeout=30, data={
        "client_id": os.environ[ENV[0]], "client_secret": os.environ[ENV[1]],
        "refresh_token": os.environ[ENV[2]], "grant_type": "refresh_token"})
    if not r.ok:
        hint = "（授權已失效，請重新執行 youtube-auth）" if "invalid_grant" in r.text else ""
        raise YouTubeError(f"授權失敗：{_reason(r)}{hint}")
    return r.json()["access_token"]


def _clean(text: str) -> str:
    return re.sub(r"[<>]", "", text)     # YouTube rejects angle brackets


def metadata(sb: dict, chapters: list[tuple[str, str]], cfg: dict) -> dict:
    day = sb["date"]
    title = _clean(f"{sb['headline']}｜AI 美股研究日報 {int(day[5:7])}/{int(day[8:10])}")[:100]
    focus = [s["visual"] for s in sb["scenes"] if s["type"] == "debate"]
    parts = [sb["headline"], ""]
    if focus:
        parts += ["今天的焦點辯論：" + "、".join(f"{v['name']}（{v['ticker']}）" for v in focus), ""]
    if chapters:
        parts += ["章節"] + [f"{at} {name}" for at, name in chapters] + [""]
    if cfg.get("site_url"):
        parts += [f"完整報告：{cfg['site_url']}", ""]
    parts.append(DISCLAIMER)
    tags = ["美股", "AI", "投資研究", "紙上交易", "SPY", *(v["ticker"] for v in focus)]
    return {"snippet": {"title": title, "description": _clean("\n".join(parts))[:4500], "tags": tags,
                        "categoryId": str(cfg.get("category_id", "27")), "defaultLanguage": "zh-TW", "defaultAudioLanguage": "zh-TW"},
            "status": {"privacyStatus": cfg.get("privacy", "unlisted"), "selfDeclaredMadeForKids": False,
                       "containsSyntheticMedia": bool(cfg.get("synthetic_label", True))}}


def _send(session: requests.Session, url: str, mp4: Path, size: int) -> dict:
    """Send the file in chunks; after a network or server error ask YouTube how much arrived and go on from there."""
    offset, failures = 0, 0
    with mp4.open("rb") as f:
        while True:
            f.seek(offset)
            chunk = f.read(CHUNK)
            headers = {"Content-Range": f"bytes {offset}-{offset + len(chunk) - 1}/{size}" if chunk else f"bytes */{size}"}
            try:
                r = session.put(url, data=chunk, headers=headers, timeout=300)
                if r.status_code in (500, 502, 503, 504):
                    raise requests.ConnectionError(f"HTTP {r.status_code}")
            except (requests.ConnectionError, requests.Timeout) as e:
                failures += 1
                if failures > 6:
                    raise YouTubeError(f"上傳中斷：{e}") from e
                time.sleep(min(60, 2 ** failures))
                try:
                    r = session.put(url, headers={"Content-Range": f"bytes */{size}"}, timeout=60)
                except (requests.ConnectionError, requests.Timeout):
                    continue
                if r.status_code >= 500:
                    continue
            if r.status_code in (200, 201):
                return r.json()
            if r.status_code != 308:
                raise YouTubeError(f"上傳失敗：{_reason(r)}")
            got = r.headers.get("Range")      # "bytes=0-8388607"; missing when nothing has arrived yet
            new = int(got.rsplit("-", 1)[1]) + 1 if got else 0
            if new > offset:
                failures = 0
            offset = new


def upload(mp4: Path, meta: dict, thumbnail: Path | None = None) -> dict:
    """{"id", "url", "privacy"}. The thumbnail is best effort (it needs a phone-verified channel)."""
    size = mp4.stat().st_size
    with requests.Session() as s:
        s.headers["Authorization"] = f"Bearer {access_token()}"
        r = s.post(UPLOAD_URL, params={"uploadType": "resumable", "part": "snippet,status", "notifySubscribers": "false"},
                   json=meta, timeout=60, headers={"X-Upload-Content-Length": str(size), "X-Upload-Content-Type": "video/mp4"})
        if not r.ok or "Location" not in r.headers:
            raise YouTubeError(f"無法開始上傳：{_reason(r)}")
        done = _send(s, r.headers["Location"], mp4, size)
        out = {"id": done["id"], "url": f"https://youtu.be/{done['id']}",
               "privacy": (done.get("status") or {}).get("privacyStatus", meta["status"]["privacyStatus"])}
        if thumbnail and thumbnail.exists():
            try:
                t = s.post(THUMB_URL, params={"videoId": out["id"], "uploadType": "media"}, data=thumbnail.read_bytes(),
                           headers={"Content-Type": "image/jpeg"}, timeout=60)
                out["thumbnail"] = t.ok
                if not t.ok:
                    log.warning("thumbnail not set: %s", _reason(t))
            except requests.RequestException as e:
                out["thumbnail"] = False
                log.warning("thumbnail not set: %s", e)
    return out


def saved(folder: Path) -> dict | None:
    p = folder / "youtube.json"
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def save(folder: Path, info: dict) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "youtube.json").write_text(json.dumps(info, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
