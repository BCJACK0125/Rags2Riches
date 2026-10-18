"""V0: run the TTS bake-off kernel on Kaggle and download the clips.  python -m rags2riches.video.bakeoff"""

import logging
import shutil
import sys

from rags2riches import kaggle_kernels
from rags2riches.paths import CACHE, ROOT

log = logging.getLogger(__name__)


def main(accelerators=("NvidiaTeslaP100", "NvidiaTeslaT4")) -> None:
    code = (ROOT / "kaggle" / "tts_bakeoff_kernel.py").read_text(encoding="utf-8")
    for accel in accelerators:
        slug = f"rags2riches-tts-bakeoff-{accel[-4:].lower()}"
        kid = kaggle_kernels.push(CACHE / "kaggle_tts" / slug, slug, code, gpu=True, internet=True, accelerator=accel)
        st = kaggle_kernels.wait(kid, 120, queue_minutes=20)
        dest = CACHE / "tts_bakeoff" / slug
        if st in ("complete", "error"):
            shutil.rmtree(dest, ignore_errors=True)
            kaggle_kernels.output(kid, dest)
            log.info("downloaded to %s (status %s)", dest, st)
            return
        kaggle_kernels.delete(kid)
    raise SystemExit("no kernel finished")


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    sys.exit(main())
