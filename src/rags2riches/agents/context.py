"""Per-ticker data packs for the agents: technicals, fundamentals, news.

Everything that needs the network happens here, so the LLM stage itself can
run offline (for example inside a Kaggle kernel with a local model).
"""

import logging
import math
import os
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from datetime import date, datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import numpy as np
import pandas as pd
import requests
import yfinance as yf

log = logging.getLogger(__name__)

_INFO_KEYS = {
    "longName": "name", "sector": "sector", "industry": "industry", "marketCap": "market_cap",
    "trailingPE": "pe_ttm", "forwardPE": "pe_forward", "pegRatio": "peg",
    "priceToSalesTrailing12Months": "ps_ttm", "priceToBook": "pb", "enterpriseToEbitda": "ev_ebitda",
    "grossMargins": "gross_margin", "operatingMargins": "operating_margin", "profitMargins": "net_margin",
    "revenueGrowth": "revenue_growth_yoy", "earningsGrowth": "earnings_growth_yoy",
    "returnOnEquity": "roe", "debtToEquity": "debt_to_equity", "freeCashflow": "free_cash_flow",
    "totalCash": "cash", "totalDebt": "debt", "dividendYield": "dividend_yield",
    "recommendationKey": "analyst_rating", "targetMeanPrice": "analyst_target_mean",
    "numberOfAnalystOpinions": "analyst_count", "fiftyTwoWeekHigh": "high_52w", "fiftyTwoWeekLow": "low_52w",
    "shortPercentOfFloat": "short_pct_float", "beta": "beta",
}


def _r(x, nd: int = 4):
    if x is None:
        return None
    try:
        x = float(x)
    except (TypeError, ValueError):
        return x
    return None if math.isnan(x) or math.isinf(x) else round(x, nd)


def technicals(prices: dict[str, pd.DataFrame], t: str) -> dict:
    c = prices["Close"][t].dropna()
    h, lo, v = prices["High"][t].reindex(c.index), prices["Low"][t].reindex(c.index), prices["Volume"][t].reindex(c.index)
    last = c.iloc[-1]
    ema12, ema26 = c.ewm(span=12).mean(), c.ewm(span=26).mean()
    macd = ema12 - ema26
    signal = macd.ewm(span=9).mean()
    delta = c.diff()
    gain = delta.clip(lower=0).ewm(alpha=1 / 14, adjust=False).mean()
    loss = (-delta.clip(upper=0)).ewm(alpha=1 / 14, adjust=False).mean()
    rsi = 100 - 100 / (1 + gain / loss.replace(0, np.nan))
    tr = pd.concat([h - lo, (h - c.shift()).abs(), (lo - c.shift()).abs()], axis=1).max(axis=1)
    atr = tr.rolling(14).mean()
    sma20, std20 = c.rolling(20).mean(), c.rolling(20).std()
    ret = lambda n: _r(last / c.iloc[-1 - n] - 1) if len(c) > n else None  # noqa: E731
    weekly = c.resample("W-FRI").last().iloc[-26:]
    return {
        "last_close": _r(last, 2), "date": str(c.index[-1].date()),
        "returns": {"1d": ret(1), "5d": ret(5), "1m": ret(21), "3m": ret(63), "6m": ret(126), "12m": ret(252)},
        "sma": {f"sma{n}": _r(c.iloc[-n:].mean(), 2) for n in (20, 50, 200)},
        "gap_to_sma": {f"sma{n}": _r(last / c.iloc[-n:].mean() - 1) for n in (20, 50, 200)},
        "rsi14": _r(rsi.iloc[-1], 1),
        "macd": {"macd": _r(macd.iloc[-1], 3), "signal": _r(signal.iloc[-1], 3),
                 "hist": _r(macd.iloc[-1] - signal.iloc[-1], 3),
                 "hist_5d_ago": _r(macd.iloc[-6] - signal.iloc[-6], 3)},
        "bollinger_pct_b": _r((last - (sma20.iloc[-1] - 2 * std20.iloc[-1])) / (4 * std20.iloc[-1]), 3),
        "atr14": _r(atr.iloc[-1], 2), "atr14_pct": _r(atr.iloc[-1] / last),
        "vol_60d_annual": _r(np.log(c).diff().iloc[-60:].std() * math.sqrt(252)),
        "high_52w": _r(c.iloc[-252:].max(), 2), "low_52w": _r(c.iloc[-252:].min(), 2),
        "pct_from_52w_high": _r(last / c.iloc[-252:].max() - 1),
        "volume_5d_vs_60d": _r(v.iloc[-5:].mean() / v.iloc[-60:].mean(), 2),
        "weekly_closes_26w": [_r(x, 2) for x in weekly.tolist()],
        "daily_closes_20d": [_r(x, 2) for x in c.iloc[-20:].tolist()],
    }


def relative_strength(prices: dict[str, pd.DataFrame], t: str, peers: list[str], bench: str = "SPY") -> dict:
    """Excess return over SPY and over the sector median, plus 60-day beta: what ratings are scored on."""
    close = prices["Close"]
    if t not in close.columns or bench not in close.columns:
        return {}
    peers = [p for p in peers if p in close.columns and p != t]
    out = {"excess_vs_spy": {}, "excess_vs_sector_median": {}}
    for name, n in (("5d", 5), ("1m", 21), ("3m", 63), ("6m", 126)):
        if len(close) <= n:
            continue
        window = close[[t, bench, *peers]]
        ret = window.iloc[-1] / window.iloc[-1 - n] - 1
        out["excess_vs_spy"][name] = _r(ret[t] - ret[bench])
        if len(peers) >= 3:
            out["excess_vs_sector_median"][name] = _r(ret[t] - ret[peers].median())
    daily = close[[t, bench]].pct_change(fill_method=None).iloc[-60:].dropna()
    if len(daily) >= 40 and daily[bench].var() > 0:
        out["beta_60d"] = _r(daily[t].cov(daily[bench]) / daily[bench].var(), 2)
    return out


def _fundamentals(tk: yf.Ticker) -> dict:
    info = tk.info or {}
    out = {v: _r(info.get(k)) for k, v in _INFO_KEYS.items() if info.get(k) is not None}
    summary = info.get("longBusinessSummary")
    if summary:
        out["business"] = summary[:700]
    try:
        cal = tk.calendar or {}
        dates = cal.get("Earnings Date") or []
        if dates:
            out["next_earnings"] = str(dates[0])
    except Exception:  # calendar endpoint is flaky
        pass
    return out


def _news(tk: yf.Ticker, days: int) -> list[dict]:
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    items = []
    for n in (tk.news or [])[:20]:
        c = n.get("content", n)
        pub = c.get("pubDate") or c.get("displayTime")
        try:
            when = datetime.fromisoformat(pub.replace("Z", "+00:00")) if pub else None
        except ValueError:
            when = None
        if when and when < cutoff:
            continue
        items.append({"date": when.date().isoformat() if when else None, "title": c.get("title"),
                      "publisher": (c.get("provider") or {}).get("displayName"),
                      "summary": (c.get("summary") or "")[:400]})
    return items[:12]


def _finnhub_news(t: str, days: int) -> list[dict]:
    key = os.getenv("FINNHUB_API_KEY")
    if not key:
        return []
    today = date.today()
    r = requests.get("https://finnhub.io/api/v1/company-news", timeout=20,
                     params={"symbol": t, "from": (today - timedelta(days=days)).isoformat(),
                             "to": today.isoformat(), "token": key})
    return [{"date": datetime.fromtimestamp(n["datetime"], timezone.utc).date().isoformat(),
             "title": n.get("headline"), "publisher": n.get("source"), "summary": (n.get("summary") or "")[:400]}
            for n in r.json()[:12]]


def _google_news(t: str, name: str | None, days: int) -> list[dict]:
    """Google News RSS (personal, non-commercial use per its terms)."""
    query = f'"{t}" stock' + (f' OR "{name}"' if name else "") + f" when:{days}d"
    r = requests.get("https://news.google.com/rss/search", timeout=20,
                     params={"q": query, "hl": "en-US", "gl": "US", "ceid": "US:en"},
                     headers={"User-Agent": "Mozilla/5.0"})
    items = []
    for it in ET.fromstring(r.content).iter("item"):
        try:
            when = parsedate_to_datetime(it.findtext("pubDate")).date().isoformat()
        except (TypeError, ValueError):
            when = None
        items.append({"date": when, "title": it.findtext("title"), "publisher": it.findtext("source"),
                      "summary": ""})
    return sorted(items, key=lambda x: x["date"] or "", reverse=True)[:12]


def _news_any(tk: yf.Ticker, t: str, name: str | None, days: int) -> list[dict]:
    for fn in (lambda: _news(tk, days), lambda: _finnhub_news(t, days), lambda: _google_news(t, name, days)):
        try:
            items = fn()
        except Exception as e:
            log.info("%s news source failed: %s", t, e)
            continue
        if items:
            return items
    return []


def _external(t: str, news_days: int) -> dict:
    tk = yf.Ticker(t)
    out = {}
    try:
        out["fundamentals"] = _fundamentals(tk)
    except Exception as e:
        log.warning("%s fundamentals unavailable: %s", t, e)
        out["fundamentals"] = {}
    out["news"] = _news_any(tk, t, out["fundamentals"].get("name"), news_days)
    return out


def build_packs(tickers: list[str], prices: dict[str, pd.DataFrame], ranked: pd.DataFrame,
                news_days: int, session: date, sectors: dict[str, str] | None = None) -> dict[str, dict]:
    sectors = sectors or {}
    with ThreadPoolExecutor(max_workers=4) as pool:
        ext = dict(zip(tickers, pool.map(lambda t: _external(t, news_days), tickers)))
    packs = {}
    for t in tickers:
        if t not in prices["Close"].columns:
            continue
        screen = {}
        if t in ranked.index:
            r = ranked.loc[t]
            screen = {"rank": int(r["rank"]), "of": len(ranked), "score": _r(r["score"], 3)}
            screen.update({c[2:]: _r(r[c], 2) for c in ranked.columns if c.startswith("z_")})
        packs[t] = {"ticker": t, "session": session.isoformat(), "technical": technicals(prices, t),
                    "relative": relative_strength(prices, t, [p for p, s in sectors.items() if s and s == sectors.get(t)]),
                    "screen": screen, **ext[t]}
    return packs


# ------------------------------------------------------------------ market-wide data
def _macro_series() -> dict:
    """VIX and the 10-year yield (Yahoo ^VIX / ^TNX); empty when unavailable."""
    out = {}
    try:
        d = yf.download(["^VIX", "^TNX"], period="6mo", auto_adjust=False, progress=False)["Close"].dropna(how="all")
        for name, col in (("vix", "^VIX"), ("us10y_pct", "^TNX")):
            s = d[col].dropna()
            out[name] = {"last": _r(s.iloc[-1], 2), "chg_5d": _r(s.iloc[-1] - s.iloc[-6], 2),
                         "chg_1m": _r(s.iloc[-1] - s.iloc[-22], 2), "pct_of_6m_range": _r(
                             (s.iloc[-1] - s.min()) / (s.max() - s.min()) if s.max() > s.min() else 0.5, 2)}
    except Exception as e:
        log.warning("VIX / yield unavailable: %s", e)
    return out


def market_pack(prices: dict[str, pd.DataFrame], factors: pd.DataFrame, sectors: dict[str, str],
                benchmarks: list[str], session: date) -> dict:
    """Breadth, sector rotation, index trend, volatility and rates for the macro analyst."""
    close = prices["Close"]
    cols = [c for c in close.columns if c in sectors and c not in benchmarks]
    c = close[cols]
    last = c.iloc[-1]
    hi52 = c.iloc[-252:].max()
    pack = {
        "session": session.isoformat(),
        "indexes": {t: {"close": _r(close[t].iloc[-1], 2), "ret_1d": _r(factors.loc[t, "ret_1d"]),
                        "ret_5d": _r(close[t].iloc[-1] / close[t].iloc[-6] - 1), "ret_1m": _r(factors.loc[t, "ret_1m"]),
                        "ret_3m": _r(factors.loc[t, "ret_3m"]), "gap_to_sma200": _r(factors.loc[t, "sma200_gap"]),
                        "pct_from_52w_high": _r(close[t].iloc[-1] / close[t].iloc[-252:].max() - 1)}
                    for t in benchmarks if t in factors.index},
        "breadth": {"pct_above_50d": _r((last > c.iloc[-50:].mean()).mean(), 3),
                    "pct_above_200d": _r((last > c.iloc[-200:].mean()).mean(), 3),
                    "pct_up_1m": _r((last > c.iloc[-22]).mean(), 3),
                    "pct_within_5pct_of_52w_high": _r((last >= 0.95 * hi52).mean(), 3),
                    "pct_20pct_below_52w_high": _r((last <= 0.80 * hi52).mean(), 3), "n": len(cols)},
    }
    f = factors.reindex(cols)
    sec = pd.Series({t: sectors[t] for t in cols})
    rot = {}
    for name, idx in sec.groupby(sec).groups.items():
        sub = f.loc[list(idx)]
        rot[name] = {"n": len(sub), "median_ret_1m": _r(sub["ret_1m"].median()), "median_ret_3m": _r(sub["ret_3m"].median())}
    pack["sectors"] = dict(sorted(rot.items(), key=lambda kv: -(kv[1]["median_ret_1m"] or 0)))
    pack |= _macro_series()
    return pack


def risk_data(prices: dict[str, pd.DataFrame], tickers: list[str], sectors: dict[str, str],
              etfs: list[str], bench: str = "SPY") -> dict:
    """Beta, volatility and pairwise correlation (60 trading days) for portfolio diagnostics."""
    close = prices["Close"]
    names = [t for t in dict.fromkeys(tickers) if t in close.columns]
    ret = close[names + ([bench] if bench not in names else [])].pct_change().iloc[-60:]
    spy = ret[bench]
    corr = ret[names].corr()

    def clean(x):
        return None if x is None or pd.isna(x) else round(float(x), 3)

    return {"etfs": [t for t in etfs if t in names],
            "sector": {t: sectors.get(t) for t in names},
            "beta": {t: clean(ret[t].cov(spy) / spy.var()) for t in names},
            "vol": {t: clean(ret[t].std() * math.sqrt(252)) for t in names},
            "corr": {a: {b: clean(corr.at[a, b]) for b in names if b != a} for a in names}}
