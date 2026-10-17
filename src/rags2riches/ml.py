"""Weekly ML scores from the Kaggle GPU kernel (LightGBM ranker + Kronos)."""

import json
import logging
from datetime import date, timedelta

import pandas as pd

from rags2riches import kaggle_kernels
from rags2riches.paths import CACHE, ROOT

log = logging.getLogger(__name__)

SLUG = "rags2riches-ml"
TEMPLATE = ROOT / "kaggle" / "ml_kernel.py"


def push(tickers: list[str], as_of: date) -> str:
    code = TEMPLATE.read_text(encoding="utf-8")
    code = code.replace("__TICKERS__", json.dumps(sorted(tickers))).replace("__AS_OF__", as_of.isoformat())
    return kaggle_kernels.push(CACHE / "kaggle_ml", SLUG, code, gpu=True, internet=True)


def load_scores(session: date, max_age_days: int) -> tuple[pd.DataFrame | None, dict]:
    """Latest kernel output if it is recent enough; (None, info) otherwise."""
    dest = CACHE / "ml_output"
    try:
        kid = f"{kaggle_kernels.username()}/{SLUG}"
        kaggle_kernels.output(kid, dest, attempts=2)
        metrics = json.loads((dest / "metrics.json").read_text())
        scores = pd.read_csv(dest / "ml_scores.csv", index_col="ticker")
    except Exception as e:
        log.warning("ML scores unavailable: %s", e)
        return None, {"error": str(e)}
    age = session - date.fromisoformat(metrics["as_of"])
    if age > timedelta(days=max_age_days) or age < timedelta(0):
        log.warning("ML scores as of %s are stale for %s", metrics["as_of"], session)
        return None, metrics | {"stale": True}
    return scores, metrics
