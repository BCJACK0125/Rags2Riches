"""Stage 1: cross-sectional factor screen."""

import numpy as np
import pandas as pd

_MIN_BARS = 253


def _ret(close: pd.DataFrame, back: int, skip: int = 0) -> pd.Series:
    return close.iloc[-1 - skip] / close.iloc[-1 - back] - 1


def _rsi(close: pd.DataFrame, n: int = 14) -> pd.Series:
    delta = close.diff().iloc[-(n * 5):]
    gain = delta.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / n, adjust=False).mean().iloc[-1]
    return 100 - 100 / (1 + gain / loss.replace(0, np.nan))


def _zscore(s: pd.Series) -> pd.Series:
    z = (s - s.mean()) / s.std()
    return z.clip(-3, 3).fillna(0)


def compute_factors(prices: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Raw factor values and reference stats, one row per ticker."""
    close, volume = prices["Close"], prices["Volume"]
    close = close.loc[:, close.iloc[-_MIN_BARS:].notna().all()]
    volume = volume[close.columns].fillna(0)
    logret = np.log(close).diff()

    df = pd.DataFrame({
        "price": close.iloc[-1],
        "ret_1d": _ret(close, 1),
        "ret_1m": _ret(close, 21),
        "ret_3m": _ret(close, 63),
        "ret_12_1": _ret(close, 252, skip=21),
        "vol_60d": logret.iloc[-60:].std() * np.sqrt(252),
        "sma200_gap": close.iloc[-1] / close.iloc[-200:].mean() - 1,
        "vol_ratio": volume.iloc[-5:].mean() / volume.iloc[-60:].mean(),
        "adv_20d": (close * volume).iloc[-20:].mean(),
        "rsi_14": _rsi(close),
    })
    df["mom_12_1"] = df["ret_12_1"]
    df["mom_3m"] = df["ret_3m"]
    df["rev_1m"] = -df["ret_1m"]
    df["low_vol"] = -df["vol_60d"]
    df["trend"] = df["sma200_gap"]
    df["volume_surge"] = np.log(df["vol_ratio"].replace(0, np.nan))
    return df


def score(factors: pd.DataFrame, cfg: dict, exclude: list[str],
          extra: pd.DataFrame | None = None, extra_weights: dict[str, float] | None = None) -> pd.DataFrame:
    """Filter by liquidity, z-score each factor and rank by the weighted composite.

    `extra` holds additional higher-is-better columns (ML scores, mined factors) with their weights in
    `extra_weights`; columns covering under half the universe are ignored. The effective weights are
    stored in `ranked.attrs["weights"]`.
    """
    df = factors.drop(index=[t for t in exclude if t in factors.index])
    df = df[(df["price"] >= cfg["min_price"]) & (df["adv_20d"] >= cfg["min_dollar_volume"])].copy()
    weights = dict(cfg["factors"])
    if extra is not None and extra_weights:
        usable = {c: w for c, w in extra_weights.items()
                  if c in extra.columns and extra[c].reindex(df.index).notna().mean() >= 0.5}
        if usable:
            scale = 1 - sum(usable.values())
            weights = {k: w * scale for k, w in weights.items()} | usable
            for c in usable:
                df[c] = extra[c].reindex(df.index)
    for name in weights:
        df[f"z_{name}"] = _zscore(df[name])
    df["score"] = sum(w * df[f"z_{name}"] for name, w in weights.items())
    df = df.sort_values("score", ascending=False)
    df["rank"] = np.arange(1, len(df) + 1)
    df.attrs["weights"] = {k: round(w, 4) for k, w in weights.items()}
    return df
