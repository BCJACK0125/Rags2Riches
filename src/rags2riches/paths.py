"""Repository paths and config loading."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "config"
DATA = ROOT / "data"
REPORTS = ROOT / "reports"
CACHE = ROOT / ".cache"


def load_config(name: str) -> dict:
    import yaml
    with open(CONFIG / f"{name}.yaml", encoding="utf-8") as f:
        return yaml.safe_load(f)


def report_dir(session: str) -> Path:
    return REPORTS / session
