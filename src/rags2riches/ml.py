"""Weekly ML scores from the Kaggle GPU kernel (LightGBM ranker + Kronos)."""

import json
import logging
from datetime import date, timedelta

import pandas as pd

from rags2riches import kaggle_kernels
from rags2riches.paths import CACHE, DATA, ROOT

log = logging.getLogger(__name__)

SLUGS = {"gpu": "rags2riches-ml", "cpu": "rags2riches-ml-cpu"}
TEMPLATE = ROOT / "kaggle" / "ml_kernel.py"
METRICS_LOG = DATA / "ml_metrics.csv"
LOGGED = ["as_of", "lgbm_valid_ic_mean", "lgbm_valid_ic_t", "lgbm_walk_ic_mean", "lgbm_walk_ic_t", "kronos_last_week_ic",
          "quality_ic_21d", "quality_coverage"]


def _push(kind: str, tickers: list[str], as_of: date) -> str:
    code = TEMPLATE.read_text(encoding="utf-8")
    code = code.replace("__TICKERS__", json.dumps(sorted(tickers))).replace("__AS_OF__", as_of.isoformat())
    slug = SLUGS[kind]
    return kaggle_kernels.push(CACHE / "kaggle_ml" / slug, slug, code, gpu=kind == "gpu", internet=True)


def _fetch(kind: str) -> tuple[pd.DataFrame, dict]:
    """Output of the kernel's latest version; raises when it has none (still queued, running, failed)."""
    dest = CACHE / "ml_output" / SLUGS[kind]
    for name in ("metrics.json", "ml_scores.csv"):   # never read a file left from an earlier download
        (dest / name).unlink(missing_ok=True)
    kaggle_kernels.output(f"{kaggle_kernels.username()}/{SLUGS[kind]}", dest, attempts=2)
    metrics = json.loads((dest / "metrics.json").read_text(encoding="utf-8"))
    return pd.read_csv(dest / "ml_scores.csv", index_col="ticker"), metrics


def refresh(tickers: list[str], as_of: date, queue_minutes: float, force: bool = False) -> str:
    """Start this week's training unless it is done or running. A GPU kernel that does not leave the
    queue within queue_minutes is replaced by a CPU kernel (slower, same scores)."""
    if not force:
        for kind, slug in SLUGS.items():
            st = kaggle_kernels.status(f"{kaggle_kernels.username()}/{slug}")
            if st == "running":
                return f"{slug} is already running"
            if st == "complete":
                try:
                    done = date.fromisoformat(_fetch(kind)[1]["as_of"])
                except Exception as e:
                    log.warning("%s has no usable output: %s", slug, e)
                    continue
                if done >= as_of:
                    return f"{slug} already has scores as of {done}"
    try:
        kid = _push("gpu", tickers, as_of)
        st = kaggle_kernels.wait(kid, queue_minutes, until_started=True)
        if st in ("running", "complete"):
            return f"{kid} is {st}"
        log.warning("%s is %s after %s min; using a CPU kernel", kid, st, queue_minutes)
    except RuntimeError as e:
        log.warning("%s; using a CPU kernel", e)
    return f"pushed {_push('cpu', tickers, as_of)}"


def load_scores(session: date, max_age_days: int) -> tuple[pd.DataFrame | None, dict]:
    """Newest kernel output that is recent enough; (None, info) otherwise."""
    found, states = [], {}
    for kind, slug in SLUGS.items():
        try:
            found.append(_fetch(kind))
        except Exception as e:
            log.warning("no ML scores from %s: %s", slug, e)
            states[kind] = kaggle_kernels.status(f"{kaggle_kernels.username()}/{slug}")
    found = sorted((f for f in found if date.fromisoformat(f[1]["as_of"]) <= session),
                   key=lambda f: (f[1]["as_of"], f[1].get("ran_at", "")))
    if not found:
        return None, {"error": "no output", "states": states}
    scores, metrics = found[-1]
    if session - date.fromisoformat(metrics["as_of"]) > timedelta(days=max_age_days):
        log.warning("ML scores as of %s are stale for %s", metrics["as_of"], session)
        return None, metrics | {"stale": True}
    return scores, metrics


def gate(metrics: dict, cfg: dict) -> dict[str, float]:
    """Weights of the scores good enough to rank stocks with: fresh is not enough, they must have predicted."""
    weights = {k: w for k, w in cfg["weights"].items() if k not in cfg.get("record_only", [])}
    ic = metrics.get("lgbm_valid_ic_mean")
    if ic is None or not ic > cfg["min_lgbm_ic"]:   # also refuses NaN
        weights.pop("ml_lgbm", None)
    return weights


def record(metrics: dict) -> None:
    """One row per training in data/ml_metrics.csv."""
    row = pd.DataFrame([metrics]).reindex(columns=LOGGED)
    if METRICS_LOG.exists():
        old = pd.read_csv(METRICS_LOG)
        row = pd.concat([old[old["as_of"] != metrics["as_of"]], row]).sort_values("as_of")
    METRICS_LOG.parent.mkdir(exist_ok=True)
    row.to_csv(METRICS_LOG, index=False, lineterminator="\n")
