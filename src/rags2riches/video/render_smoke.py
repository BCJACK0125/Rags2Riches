"""V1: render a slice of the Remotion project in a CPU-only Kaggle kernel to learn if it works and how fast."""

import base64
import io
import json
import logging
import shutil
import sys
import zipfile
from pathlib import Path

from rags2riches import kaggle_kernels
from rags2riches.paths import CACHE, ROOT

log = logging.getLogger(__name__)


def project_zip(video_dir: Path, props: dict) -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in video_dir.rglob("*"):
            rel = p.relative_to(video_dir)
            if p.is_dir() or rel.parts[0] in ("node_modules", "out", ".git") or rel.name == "tsconfig.tsbuildinfo":
                continue
            z.write(p, f"video/{rel.as_posix()}")
        z.writestr("video/props.json", json.dumps(props, ensure_ascii=False))
    return buf.getvalue()


def main(video_dir: str, storyboard: str, frames: str = "0-299") -> None:
    sb = json.loads(Path(storyboard).read_text(encoding="utf-8"))
    payload = base64.b64encode(project_zip(Path(video_dir), {"storyboard": sb, "audio": None})).decode()
    code = (ROOT / "kaggle" / "render_smoke_kernel.py").read_text(encoding="utf-8")
    code = code.replace('"__PAYLOAD__"', f'"{payload}"').replace('"__FRAMES__"', f'"{frames}"')
    slug = "rags2riches-render-smoke"
    kid = kaggle_kernels.push(CACHE / "kaggle_render" / slug, slug, code, gpu=False, internet=True)
    st = kaggle_kernels.wait(kid, 90)
    dest = CACHE / "render_smoke"
    shutil.rmtree(dest, ignore_errors=True)
    kaggle_kernels.output(kid, dest)
    log.info("status %s, downloaded to %s", st, dest)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    main(*sys.argv[1:])
