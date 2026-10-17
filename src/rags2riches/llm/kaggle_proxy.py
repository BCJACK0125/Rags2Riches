"""Short-lived Kaggle Model Proxy credentials via `kaggle benchmarks auth`."""

import logging
import os
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

log = logging.getLogger(__name__)

_MARGIN = timedelta(minutes=15)
last_error: str | None = None


def _expiry() -> datetime | None:
    raw = os.getenv("MODEL_PROXY_EXPIRY_TIME")
    if not raw:
        return None
    try:
        return datetime.fromisoformat(raw.rstrip("Z")).replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def ensure_credentials() -> bool:
    """Make MODEL_PROXY_URL / MODEL_PROXY_API_KEY valid for at least 15 more minutes."""
    exp = _expiry()
    if os.getenv("MODEL_PROXY_API_KEY") and exp and exp - datetime.now(timezone.utc) > _MARGIN:
        return True
    with tempfile.TemporaryDirectory() as tmp:
        env_file = Path(tmp) / "proxy.env"
        try:
            subprocess.run([sys.executable, "-m", "kaggle", "benchmarks", "auth", "-y", "--env-file", str(env_file)],
                           check=True, capture_output=True, text=True, timeout=60)
        except (subprocess.SubprocessError, OSError) as e:
            global last_error
            out = ((getattr(e, "stdout", "") or "") + (getattr(e, "stderr", "") or "")).strip()
            last_error = f"kaggle benchmarks auth 失敗：{' '.join(out.split())[:200] if out else e}"
            log.warning("%s", last_error)
            return False
        for line in env_file.read_text().splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                os.environ[k.strip()] = v.strip()
    return bool(os.getenv("MODEL_PROXY_API_KEY"))


def normalize_env() -> None:
    """Tolerate common secret-pasting mistakes: surrounding whitespace, or the whole kaggle.json."""
    import json
    key = os.getenv("KAGGLE_KEY", "")
    stripped = key.strip()
    if stripped.startswith("{"):
        try:
            data = json.loads(stripped)
            os.environ["KAGGLE_KEY"] = data.get("key", "")
            os.environ.setdefault("KAGGLE_USERNAME", data.get("username", ""))
            log.warning("KAGGLE_KEY contained the whole kaggle.json; using its 'key' field")
        except json.JSONDecodeError:
            pass
    elif key and stripped != key:
        os.environ["KAGGLE_KEY"] = stripped
    user = os.getenv("KAGGLE_USERNAME")
    if user and user.strip() != user:
        os.environ["KAGGLE_USERNAME"] = user.strip()
