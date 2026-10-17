"""Performance statistics from a NAV series, fund-factsheet style."""

import math

import numpy as np
import pandas as pd

TRADING_DAYS = 252
MIN_OBS = 20   # ratios on fewer daily returns than this are not reported


def _max_drawdown(nav: pd.Series) -> float:
    return float((nav / nav.cummax() - 1).min()) if len(nav) else 0.0


def performance(nav: pd.Series, bench: pd.Series | None = None) -> dict:
    """nav / bench: values indexed by date (same index)."""
    nav = nav.astype(float)
    out = {"start": str(nav.index[0]), "end": str(nav.index[-1]), "days": len(nav),
           "nav": float(nav.iloc[-1]), "total_return": float(nav.iloc[-1] / nav.iloc[0] - 1),
           "ret_1d": float(nav.iloc[-1] / nav.iloc[-2] - 1) if len(nav) > 1 else 0.0,
           "max_drawdown": _max_drawdown(nav),
           "current_drawdown": float(nav.iloc[-1] / nav.max() - 1)}
    rets = nav.pct_change().dropna()
    n = len(rets)
    for k in ("cagr", "volatility", "sharpe", "sortino", "calmar", "beta", "alpha", "tracking_error",
              "information_ratio"):
        out[k] = None
    if n >= MIN_OBS:
        years = n / TRADING_DAYS
        out["cagr"] = float((1 + out["total_return"]) ** (1 / years) - 1)
        vol = float(rets.std() * math.sqrt(TRADING_DAYS))
        out["volatility"] = vol
        out["sharpe"] = float(rets.mean() / rets.std() * math.sqrt(TRADING_DAYS)) if rets.std() > 0 else None
        downside = rets[rets < 0].std()
        out["sortino"] = float(rets.mean() / downside * math.sqrt(TRADING_DAYS)) if downside and downside > 0 else None
        out["calmar"] = float(out["cagr"] / abs(out["max_drawdown"])) if out["max_drawdown"] < 0 else None
        if bench is not None:
            b = bench.astype(float).pct_change().dropna().reindex(rets.index)
            if b.var() > 0:
                beta = float(rets.cov(b) / b.var())
                out["beta"] = beta
                out["alpha"] = float((rets.mean() - beta * b.mean()) * TRADING_DAYS)
                active = rets - b
                te = float(active.std() * math.sqrt(TRADING_DAYS))
                out["tracking_error"] = te
                out["information_ratio"] = float(active.mean() * TRADING_DAYS / te) if te > 0 else None
    if bench is not None:
        out["bench_return"] = float(bench.iloc[-1] / bench.iloc[0] - 1)
        out["excess_return"] = out["total_return"] - out["bench_return"]
    return out


def trade_stats(ledger: pd.DataFrame, nav: pd.Series) -> dict:
    sells = ledger[ledger["side"] == "SELL"]
    wins = sells[sells["realized_pnl"] > 0]
    losses = sells[sells["realized_pnl"] < 0]
    avg_nav = float(nav.mean()) if len(nav) else 0.0
    years = max(len(nav), 1) / TRADING_DAYS
    traded = float(ledger["value"].sum()) if len(ledger) else 0.0
    return {
        "n_trades": int(len(ledger)),
        "n_closed": int(len(sells)),
        "win_rate": float(len(wins) / len(sells)) if len(sells) else None,
        "avg_win": float(wins["realized_pnl"].mean()) if len(wins) else None,
        "avg_loss": float(losses["realized_pnl"].mean()) if len(losses) else None,
        "realized_pnl": float(sells["realized_pnl"].sum()) if len(sells) else 0.0,
        "costs": float(ledger["cost"].sum()) if len(ledger) else 0.0,
        # one-way turnover, annualised
        "turnover": float(traded / 2 / avg_nav / years) if avg_nav and len(nav) >= MIN_OBS else None,
    }


def attribution(holdings: pd.DataFrame, ledger: pd.DataFrame, start: str, end: str) -> pd.DataFrame:
    """P&L per ticker between two session dates (exclusive start, inclusive end).

    pnl = value_end - value_start - net cash spent buying + realized cash from selling - costs
    """
    h = holdings.copy()
    v_end = h[h["date"] == end].set_index("ticker")["value"]
    v_start = h[h["date"] == start].set_index("ticker")["value"] if start else pd.Series(dtype=float)
    lg = ledger[(ledger["date"] > (start or "")) & (ledger["date"] <= end)].copy()
    lg["signed"] = np.where(lg["side"] == "BUY", lg["value"], -lg["value"])
    flows = lg.groupby("ticker")["signed"].sum()
    costs = lg.groupby("ticker")["cost"].sum()
    tickers = sorted(set(v_end.index) | set(v_start.index) | set(flows.index))
    rows = []
    for t in tickers:
        pnl = v_end.get(t, 0.0) - v_start.get(t, 0.0) - flows.get(t, 0.0) - costs.get(t, 0.0)
        rows.append({"ticker": t, "pnl": round(float(pnl), 2)})
    return pd.DataFrame(rows, columns=["ticker", "pnl"]).sort_values("pnl", ascending=False)
