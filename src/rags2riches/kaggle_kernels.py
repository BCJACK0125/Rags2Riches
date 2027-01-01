"""Push private Kaggle kernels, poll their status and fetch their output (Kaggle CLI)."""

import json
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

log = logging.getLogger(__name__)


def username() -> str:
    user = os.getenv("KAGGLE_USERNAME")
    if user:
        return user
    cfg = Path.home() / ".kaggle" / "kaggle.json"
    return json.loads(cfg.read_text())["username"]


def _cli(*args: str, timeout: int = 300) -> subprocess.CompletedProcess:
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")   # the CLI prints box characters
    return subprocess.run([sys.executable, "-m", "kaggle", *args], capture_output=True, text=True,
                          timeout=timeout, encoding="utf-8", errors="replace", env=env)


def push(folder: Path, slug: str, code: str, gpu: bool = True, internet: bool = True,
         accelerator: str = "NvidiaTeslaT4") -> str:
    """Write kernel.py + metadata into `folder` and push it; returns 'user/slug'."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "kernel.py").write_text(code, encoding="utf-8", newline="\n")
    kid = f"{username()}/{slug}"
    meta = {"id": kid, "title": slug, "code_file": "kernel.py", "language": "python", "kernel_type": "script",
            "is_private": True, "enable_gpu": gpu, "enable_internet": internet, "enable_tpu": False,
            "dataset_sources": [], "competition_sources": [], "kernel_sources": [], "model_sources": []}
    if gpu:
        meta["machine_shape"] = accelerator
    (folder / "kernel-metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    args = ["kernels", "push", "-p", str(folder)]
    if gpu:
        args += ["--accelerator", accelerator]
    r = _cli(*args)
    log.info("kaggle push %s: %s %s", kid, r.stdout.strip()[-300:], r.stderr.strip()[-300:])
    if r.returncode != 0 or "error" in (r.stdout + r.stderr).lower():
        raise RuntimeError(f"kaggle push failed: {' '.join((r.stdout + r.stderr).split())[:200]}")
    return kid


def status(kid: str) -> str:
    """'running', 'queued', 'complete', 'error', 'cancelled' ... or 'unknown' on a CLI/network error."""
    try:
        r = _cli("kernels", "status", kid, timeout=120)
    except subprocess.TimeoutExpired:
        return "unknown"
    text = (r.stdout + r.stderr).lower()
    for s in ("complete", "error", "cancel", "running", "queued"):
        if s in text:
            return "cancelled" if s == "cancel" else s
    return "unknown"


def wait(kid: str, timeout_minutes: float, queue_minutes: float | None = None, poll_seconds: int = 60,
         until_started: bool = False) -> str:
    """Poll until a terminal status, or until it runs with `until_started`. Returns 'queue-timeout' if it
    never left the queue in time."""
    start = time.time()
    deadline = start + timeout_minutes * 60
    st = "unknown"
    while time.time() < deadline:
        st = status(kid)
        log.info("%s: %s", kid, st)
        if st in ("complete", "error", "cancelled") or (until_started and st == "running"):
            return st
        if st == "queued" and queue_minutes and time.time() - start > queue_minutes * 60:
            return "queue-timeout"
        time.sleep(poll_seconds)
    return st


def delete(kid: str) -> None:
    r = _cli("kernels", "delete", kid, "-y", timeout=120)
    log.info("deleted %s: %s", kid, (r.stdout + r.stderr).strip()[-200:])


def output(kid: str, dest: Path, attempts: int = 3) -> list[Path]:
    dest.mkdir(parents=True, exist_ok=True)
    last = ""
    for attempt in range(attempts):
        r = _cli("kernels", "output", kid, "-p", str(dest), "-o", timeout=600)
        if r.returncode == 0:
            return [p for p in dest.iterdir() if p.is_file()]
        last = (r.stdout + r.stderr).strip()   # the CLI prints some errors on stdout
        log.warning("kaggle output attempt %d: %s", attempt + 1, last[-300:])
        time.sleep(20)
    raise RuntimeError(f"could not download output of {kid}: {' '.join(last.split())[:200]}")
