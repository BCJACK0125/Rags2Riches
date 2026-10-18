# Rags2Riches V1: can a Kaggle kernel (CPU only) install Node + Chrome and render the Remotion project, and how fast?
# Payload: zip of the video/ project (without node_modules) + props.json, embedded below as base64.

import base64
import io
import json
import os
import shutil
import subprocess
import time
import zipfile

PAYLOAD = "__PAYLOAD__"
OUT = "/kaggle/working"
WORK = "/tmp/vid"
T0 = time.time()
FRAMES = "__FRAMES__"          # e.g. "0-299"


def log(msg):
    line = f"[{time.time() - T0:6.0f}s] {msg}"
    print(line, flush=True)
    open(f"{OUT}/log.txt", "a", encoding="utf-8").write(line + "\n")


def sh(cmd, timeout=1800, cwd=None):
    t = time.time()
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=timeout, cwd=cwd)
    log(f"$ {cmd[:110]} -> {r.returncode} ({time.time() - t:.0f}s) {(r.stdout + r.stderr)[-400:]!r}")
    return r.returncode, r.stdout + r.stderr


os.makedirs(WORK, exist_ok=True)
zipfile.ZipFile(io.BytesIO(base64.b64decode(PAYLOAD))).extractall(WORK)
log(f"cpus={os.cpu_count()} mem={sh('free -g | head -2')[1][:120]!r}")
log(f"node: {sh('node --version')[1].strip()}")
if sh("node --version")[0] != 0 or int((sh("node --version")[1].strip() or 'v0').lstrip('v').split('.')[0] or 0) < 20:
    sh("curl -fsSL https://deb.nodesource.com/setup_22.x | bash - && apt-get install -y nodejs", timeout=900)
sh("apt-get update -qq", timeout=300)
sh("apt-get install -y -qq fonts-noto-cjk libnss3 libdbus-1-3 libatk1.0-0 libgbm-dev libxrandr2 libxkbcommon-dev "
   "libxfixes3 libxcomposite1 libxdamage1 libatk-bridge2.0-0 libpango-1.0-0 libcairo2 libcups2 libasound2t64 "
   "|| apt-get install -y -qq libasound2", timeout=900)
sh("fc-list | grep -i 'noto sans cjk' | head -2")
video = f"{WORK}/video"
rc, _ = sh("npm ci --no-audit --no-fund", cwd=video, timeout=900)
sh("npx remotion browser ensure", cwd=video, timeout=600)
t = time.time()
rc, o = sh(f"npx remotion render Daily out/smoke.mp4 --props=props.json --concurrency={os.cpu_count()} "
           f"{'--frames=' + FRAMES if FRAMES != '' else ''} --log=info", cwd=video, timeout=3000)
n = 300 if FRAMES == "0-299" else None
log(f"render exit {rc}: {time.time() - t:.0f}s for {FRAMES or 'all'} frames")
if os.path.exists(f"{video}/out/smoke.mp4"):
    shutil.move(f"{video}/out/smoke.mp4", f"{OUT}/smoke.mp4")
log("done")
