"""Render the video with Remotion on this machine (the GitHub Actions runner, or a PC with Node 20+).

Kaggle only makes the voice-over: since 2026-12-30 it cancels a kernel seconds after Remotion starts
its headless browser (docs/VIDEO_PLAN.md section 18).
"""

import json
import logging
import os
import shutil
import subprocess
import time
from pathlib import Path

log = logging.getLogger(__name__)


def _run(video: Path, *cmd: str, minutes: float) -> None:
    exe = shutil.which(cmd[0])   # npm and npx are .cmd files on Windows
    if exe is None:
        raise RuntimeError(f"{cmd[0]} not found: Node.js 20+ is needed to render")
    t = time.time()
    try:
        r = subprocess.run([exe, *cmd[1:]], cwd=video, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", timeout=minutes * 60)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"{' '.join(cmd[:3])} stopped after {minutes} min") from None
    log.info("%s -> %d (%.0fs)", " ".join(cmd[:4]), r.returncode, time.time() - t)
    if r.returncode:
        raise RuntimeError(f"{' '.join(cmd[:3])} failed: {(r.stdout + r.stderr)[-1500:]}")


def _prepare(sb: dict, audio: dict | None, dest: Path, video: Path) -> Path:
    """Install Remotion when needed and write the input file."""
    props = dest / "props.json"
    # strict JSON: a NaN fails here with a clear message instead of inside Remotion
    props.write_text(json.dumps({"storyboard": sb, "audio": audio}, ensure_ascii=False, allow_nan=False), encoding="utf-8")
    if not (video / "node_modules").exists():
        _run(video, "npm", "ci", "--no-audit", "--no-fund", minutes=15)
    _run(video, "npx", "remotion", "browser", "ensure", minutes=10)
    return props


def _still(video: Path, dest: Path, props: Path) -> None:
    try:   # YouTube accepts thumbnails up to 2 MB; the video is fine without one
        _run(video, "npx", "remotion", "still", "Thumbnail", str(dest / "thumbnail.jpg"), f"--props={props}",
             "--image-format=jpeg", "--jpeg-quality=88", "--scale=0.6667", minutes=5)
    except RuntimeError as e:
        log.warning("no thumbnail: %s", e)


def thumbnail(sb: dict, dest: Path, video: Path) -> None:
    """Only thumbnail.jpg, for a video that already exists."""
    _still(video, dest, _prepare(sb, None, dest, video))


def render(sb: dict, voice: Path | None, dest: Path, video: Path, minutes: float) -> dict:
    """Write daily.mp4 and thumbnail.jpg to `dest`. `voice` holds audio.json and audio/*.wav; None = silent."""
    dest.mkdir(parents=True, exist_ok=True)
    clips = video / "public" / "audio"
    shutil.rmtree(clips, ignore_errors=True)      # never mix in clips of another day
    index = None
    if voice is not None:
        index = json.loads((voice / "audio.json").read_text(encoding="utf-8"))
        shutil.copytree(voice / "audio", clips)
    props = _prepare(sb, index, dest, video)
    t = time.time()
    _run(video, "npx", "remotion", "render", "Daily", str(dest / "daily.mp4"), f"--props={props}",
         f"--concurrency={os.cpu_count()}", "--log=info", minutes=minutes)
    seconds = round(time.time() - t)
    _still(video, dest, props)
    return {"render_s": seconds}
