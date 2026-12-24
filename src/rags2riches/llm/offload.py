"""Run the LLM stage on a free GPU with a local model when no API provider works.

kaggle: push a private kernel (Ollama + model), wait for it, download llm_out.json.
colab:  drive a free-tier Colab T4 with the official google-colab-cli. Needs the
        COLAB_CLI_CONFIG secret (see docs/SETUP.md). Free Colab favours interactive
        use, so this is the last resort and may be cut off.
"""

import base64
import io
import json
import logging
import os
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path

from rags2riches import kaggle_kernels
from rags2riches.paths import CACHE, ROOT

log = logging.getLogger(__name__)

RUNNER = ROOT / "kaggle" / "llm_runner.py"
_FILES = ["__init__.py", "agents/__init__.py", "agents/stage.py", "agents/prompts.py",
          "llm/__init__.py", "llm/client.py", "llm/kaggle_proxy.py"]


def _payload(bundle: dict, cfg: dict) -> bytes:
    buf = io.BytesIO()
    pkg = ROOT / "src" / "rags2riches"
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for f in _FILES:
            z.write(pkg / f, f"src/rags2riches/{f}")
        z.writestr("bundle.json", json.dumps(bundle, ensure_ascii=False, default=str))
        z.writestr("llm_cfg.json", json.dumps(cfg, ensure_ascii=False))
    return buf.getvalue()


def _runner(model: str, payload_b64: str | None) -> str:
    code = RUNNER.read_text(encoding="utf-8").replace("__MODEL__", model)
    return code.replace('"__PAYLOAD__"', f'"{payload_b64}"') if payload_b64 else code


# ------------------------------------------------------------------ Kaggle
def _kaggle(bundle: dict, cfg: dict) -> dict | None:
    """Try each accelerator pool in turn; a kernel stuck in the queue is deleted so it cannot run later."""
    off = cfg["offload"]
    code = _runner(off["model"], base64.b64encode(_payload(bundle, cfg)).decode())
    slug_base = f"{off['kaggle_kernel']}-{bundle['session']}"
    for accel in off.get("kaggle_accelerators", ["NvidiaTeslaT4"]):
        slug = f"{slug_base}-{accel[-4:].lower()}"
        kid = kaggle_kernels.push(CACHE / "kaggle_llm" / slug, slug, code, gpu=True, internet=True,
                                  accelerator=accel)
        st = kaggle_kernels.wait(kid, off["timeout_minutes"], queue_minutes=off.get("queue_minutes", 20))
        if st == "complete":
            dest = CACHE / "kaggle_llm_out" / slug
            shutil.rmtree(dest, ignore_errors=True)
            kaggle_kernels.output(kid, dest)
            return json.loads((dest / "llm_out.json").read_text(encoding="utf-8"))
        log.warning("kernel %s ended as %s", kid, st)
        if st in ("queue-timeout", "queued", "running", "unknown"):
            kaggle_kernels.delete(kid)
    raise RuntimeError("no Kaggle GPU kernel completed")


# ------------------------------------------------------------------ Colab
def _colab_home() -> Path | None:
    blob = os.getenv("COLAB_CLI_CONFIG")
    if not blob:
        return None
    home = CACHE / "colab_home"
    if not home.exists():
        home.mkdir(parents=True)
        with tarfile.open(fileobj=io.BytesIO(base64.b64decode(blob)), mode="r:gz") as tar:
            tar.extractall(home, filter="data")
    return home


def _colab(args: list[str], home: Path, stdin: str | None = None, timeout: int = 600) -> str:
    exe = shutil.which("colab") or str(Path(sys.executable).parent / "colab")
    env = dict(os.environ, HOME=str(home))
    r = subprocess.run([exe, "--auth", "oauth2", *args], input=stdin, capture_output=True, text=True,
                       timeout=timeout, env=env)
    if r.returncode != 0:
        raise RuntimeError(f"colab {args[0]} failed: {r.stderr[-400:]}")
    return r.stdout


def _colab_run(bundle: dict, cfg: dict) -> dict | None:
    home = _colab_home()
    if home is None:
        log.info("COLAB_CLI_CONFIG not set; Colab offload skipped")
        return None
    if not shutil.which("colab"):
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "google-colab-cli"], check=True)
    work = CACHE / "colab_job"
    work.mkdir(parents=True, exist_ok=True)
    (work / "payload.zip").write_bytes(_payload(bundle, cfg))
    (work / "runner.py").write_text(_runner(cfg["offload"]["model"], None), encoding="utf-8")
    session = "r2r"
    _colab(["new", "-s", session, "--gpu", "T4"], home, timeout=900)
    try:
        _colab(["upload", "-s", session, str(work / "payload.zip"), "/content/payload.zip"], home)
        _colab(["upload", "-s", session, str(work / "runner.py"), "/content/runner.py"], home)
        _colab(["exec", "-s", session], home, stdin=(
            "import subprocess, os\n"
            "p = subprocess.Popen(['python', '/content/runner.py'], env=dict(os.environ, R2R_OUT='/content/out'),"
            " stdout=open('/content/run.log','w'), stderr=subprocess.STDOUT, start_new_session=True)\n"
            "open('/content/run.pid','w').write(str(p.pid))\n"))
        deadline = time.time() + cfg["offload"]["timeout_minutes"] * 60
        poll = ("import os\npid=int(open('/content/run.pid').read())\n"
                "alive=os.path.exists(f'/proc/{pid}')\ndone=os.path.exists('/content/out/DONE')\n"
                "print(f'STATUS alive={alive} done={done}')\n")
        while time.time() < deadline:
            time.sleep(60)
            try:
                status = _colab(["exec", "-s", session], home, stdin=poll, timeout=180)
            except (RuntimeError, subprocess.TimeoutExpired) as e:
                log.warning("colab poll failed: %s", e)
                continue
            if "done=True" in status:
                dest = work / "llm_out.json"
                _colab(["download", "-s", session, "/content/out/llm_out.json", str(dest)], home)
                return json.loads(dest.read_text(encoding="utf-8"))
            if "alive=False" in status:
                raise RuntimeError("Colab runner exited without output")
        raise RuntimeError("Colab runner timed out")
    finally:
        try:
            _colab(["stop", "-s", session], home, timeout=300)
        except Exception as e:
            log.warning("could not stop Colab session: %s", e)


def offload_stage(target: str, bundle: dict, cfg: dict) -> dict | None:
    log.info("offloading LLM stage to %s", target)
    # One local GPU answers one request at a time, so repeats would only eat into the time limit.
    bundle = bundle | {"debate": bundle["debate"] | {"manager_samples": 1}}
    if target == "kaggle":
        return _kaggle(bundle, cfg)
    if target == "colab":
        return _colab_run(bundle, cfg)
    raise ValueError(f"unknown offload target {target}")
