"""Stock universe: S&P 500 and Nasdaq-100 constituents from Wikipedia."""

import logging
from datetime import date, timedelta
from io import StringIO

import pandas as pd
import requests

from rags2riches.paths import DATA, load_config

log = logging.getLogger(__name__)

UNIVERSE_CSV = DATA / "universe.csv"
_WIKI_HEADERS = {"User-Agent": "Rags2Riches/0.1 (research bot; github.com/BCJACK0125)"}
# api.nasdaq.com rejects non-browser user agents.
_NASDAQ_HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                                 "(KHTML, like Gecko) Chrome/130.0 Safari/537.36",
                   "Accept": "application/json"}


def _fetch_sp500() -> pd.DataFrame:
    url = "https://en.wikipedia.org/wiki/List_of_S%26P_500_companies"
    columns = {"Symbol": "ticker", "Security": "name", "GICS Sector": "sector"}
    html = requests.get(url, headers=_WIKI_HEADERS, timeout=30).text
    for table in pd.read_html(StringIO(html)):
        if set(columns) <= set(table.columns):
            return table[list(columns)].rename(columns=columns)
    raise ValueError(f"constituents table not found on {url}")


def _fetch_nasdaq100() -> pd.DataFrame:
    url = "https://api.nasdaq.com/api/quote/list-type/nasdaq100"
    rows = requests.get(url, headers=_NASDAQ_HEADERS, timeout=30).json()["data"]["data"]["rows"]
    df = pd.DataFrame(rows).rename(columns={"symbol": "ticker", "companyName": "name"})
    df["name"] = df["name"].str.replace(r"\s+(Class [A-C] )?(Common Stock|Ordinary Shares|"
                                        r"American Depositary Shares).*$", "", regex=True)
    df["sector"] = None  # the API leaves sector empty; filled from S&P 500 where possible
    return df[["ticker", "name", "sector"]]


_SOURCES = {"sp500": _fetch_sp500, "nasdaq100": _fetch_nasdaq100}


def refresh_universe() -> pd.DataFrame:
    frames = []
    for index in load_config("universe")["indexes"]:
        df = _SOURCES[index]()
        df["ticker"] = df["ticker"].str.strip().str.replace(".", "-", regex=False)
        df["index"] = index
        frames.append(df)
    df = pd.concat(frames)
    df = (df.groupby("ticker", as_index=False)
            .agg(name=("name", "first"), sector=("sector", "first"),
                 index=("index", lambda s: "|".join(sorted(set(s))))))
    df["sector"] = df["sector"].fillna("Unknown")
    df["updated"] = date.today().isoformat()
    DATA.mkdir(exist_ok=True)
    df.sort_values("ticker").to_csv(UNIVERSE_CSV, index=False)
    log.info("universe refreshed: %d tickers", len(df))
    return df


def load_universe() -> pd.DataFrame:
    """Saved universe, refreshed from Wikipedia when older than `refresh_days`."""
    cfg = load_config("universe")
    if UNIVERSE_CSV.exists():
        df = pd.read_csv(UNIVERSE_CSV)
        age = date.today() - date.fromisoformat(df["updated"].iloc[0])
        if age <= timedelta(days=cfg["refresh_days"]):
            return df
    try:
        return refresh_universe()
    except Exception as e:  # network or page layout change
        if UNIVERSE_CSV.exists():
            log.warning("universe refresh failed (%s); using saved list", e)
            return pd.read_csv(UNIVERSE_CSV)
        raise
