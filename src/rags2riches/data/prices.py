"""Daily OHLCV bars from Yahoo Finance, cached per session."""

import logging
import time
from datetime import date, timedelta

import pandas as pd
import yfinance as yf

from rags2riches.paths import CACHE

log = logging.getLogger(__name__)

FIELDS = ["Open", "High", "Low", "Close", "Volume"]
_CHUNK = 100
_RETRIES = 3


def _download(tickers: list[str], start: date, end: date) -> pd.DataFrame:
    for attempt in range(1, _RETRIES + 1):
        try:
            df = yf.download(tickers, start=start, end=end, auto_adjust=True,
                             group_by="column", threads=True, progress=False)
            if not df.empty:
                return df
        except Exception as e:
            log.warning("yfinance attempt %d failed: %s", attempt, e)
        time.sleep(10 * attempt)
    return pd.DataFrame()


def load_prices(tickers: list[str], session: date, history_days: int) -> dict[str, pd.DataFrame]:
    """Wide frames (date x ticker) per field, up to and including `session`."""
    cache = CACHE / f"prices_{session.isoformat()}_{history_days}.pkl"
    if cache.exists():
        wide = pd.read_pickle(cache)
    else:
        start, end = session - timedelta(days=history_days), session + timedelta(days=1)
        parts = []
        for i in range(0, len(tickers), _CHUNK):
            chunk = tickers[i:i + _CHUNK]
            df = _download(chunk, start, end)
            if df.empty:
                log.error("no data for chunk starting %s", chunk[0])
                continue
            parts.append(df[FIELDS])
        wide = pd.concat(parts, axis=1)
        wide.index = pd.to_datetime(wide.index).tz_localize(None)
        wide = wide.loc[:pd.Timestamp(session)]
        CACHE.mkdir(exist_ok=True)
        wide.to_pickle(cache)
    frames = {f: wide[f].dropna(axis=1, how="all") for f in FIELDS}
    last = frames["Close"].index[-1].date()
    if last != session:
        raise RuntimeError(f"latest bar is {last}, expected {session}; data not updated yet")
    return frames
