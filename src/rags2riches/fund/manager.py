"""Daily fund cycle: roll portfolios forward to the session, then set new targets."""

import logging
from datetime import date

import pandas as pd

from rags2riches.data.calendar import sessions_between
from rags2riches.fund.metrics import performance, trade_stats
from rags2riches.fund.portfolio import Portfolio

log = logging.getLogger(__name__)


def apply_limits(targets: dict[str, dict], sectors: dict[str, str], cfg: dict) -> dict[str, dict]:
    """Cap single-name weight, sector weight, position count and gross exposure."""
    core = set(cfg.get("core_etfs", []))
    items = sorted(((t, dict(s)) for t, s in targets.items() if s.get("weight", 0) > 0 and t not in core),
                   key=lambda kv: -kv[1]["weight"])[:cfg["max_positions"]]
    sector_used: dict[str, float] = {}
    out = {t: dict(s) for t, s in targets.items() if t in core and s.get("weight", 0) > 0}
    for t, spec in items:
        w = min(spec["weight"], cfg["max_weight"])
        sec = sectors.get(t, "Unknown")
        room = cfg["max_sector"] - sector_used.get(sec, 0.0)
        w = min(w, max(room, 0.0))
        if w <= 0.001:
            continue
        sector_used[sec] = sector_used.get(sec, 0.0) + w
        spec["weight"] = round(w, 4)
        out[t] = spec
    gross = sum(s["weight"] for s in out.values())
    if gross > cfg["max_gross"]:
        for s in out.values():
            s["weight"] = round(s["weight"] * cfg["max_gross"] / gross, 4)
    # Zero-weight entries (explicit exits) pass through untouched.
    out.update({t: s for t, s in targets.items() if s.get("weight", 0) <= 0 and t not in out})
    return out


def roll_forward(port: Portfolio, prices: dict[str, pd.DataFrame], session: date, cfg: dict) -> list[date]:
    """Execute pending orders, mark to market and check stops for each unprocessed session."""
    last = port.last_nav_date
    if last and last >= session:
        return []
    days = sessions_between(last, session) if last else [session]
    bench = cfg["benchmark"]
    for d in days:
        ts = pd.Timestamp(d)
        if ts not in prices["Close"].index:
            log.warning("%s: no bars for %s; skipped", port.name, d)
            continue
        port.fills_today = []
        if port.pending and port.pending["decided"] < d.isoformat():
            port.execute_pending(d, prices["Open"].loc[ts], cfg["cost_bps"], cfg["min_trade_pct"])
        close = prices["Close"].loc[ts]
        port.mark(d, close, float(close[bench]), cfg["initial_cash"])
        port.add_exits(d, port.stop_exits(close), close)
    return days


def quant_targets(port: Portfolio, ranked: pd.DataFrame, session: date, cfg: dict,
                  sectors: dict[str, str]) -> dict[str, dict] | None:
    """Top-N equal weight with a holding buffer; None when it is not a rebalance day."""
    qcfg = cfg["portfolios"]["quant"]
    if port.last_rebalance:
        since = len(sessions_between(date.fromisoformat(port.last_rebalance), session))
        if since < qcfg["rebalance_every"]:
            return None
    n = qcfg["n_holdings"]
    keep = [t for t in port.shares() if t in ranked.index and ranked.loc[t, "rank"] <= qcfg["keep_rank"]]
    picks = sorted(keep, key=lambda t: ranked.loc[t, "rank"])
    sector_count: dict[str, int] = {}
    for t in picks:
        sector_count[sectors.get(t, "Unknown")] = sector_count.get(sectors.get(t, "Unknown"), 0) + 1
    max_per_sector = max(1, int(cfg["max_sector"] * n))
    for t in ranked.index:
        if len(picks) >= n:
            break
        sec = sectors.get(t, "Unknown")
        if t in picks or sector_count.get(sec, 0) >= max_per_sector:
            continue
        picks.append(t)
        sector_count[sec] = sector_count.get(sec, 0) + 1
    w = min(1.0 / n, cfg["max_weight"])
    targets = {t: {"weight": w, "reason": f"量化排名 #{int(ranked.loc[t, 'rank'])}"} for t in picks}
    port.last_rebalance = session.isoformat()
    return apply_limits(targets, sectors, cfg)


def summarize(port: Portfolio, cfg: dict, close: pd.Series) -> dict:
    nav = port.nav.set_index("date")
    perf = performance(nav["nav"], nav["bench_nav"])
    stats = trade_stats(port.ledger, nav["nav"])
    weights = port.weights(close)
    pending = []
    if port.pending:
        for t, spec in sorted(port.pending["targets"].items(), key=lambda kv: -kv[1].get("weight", 0)):
            cur = weights.get(t, 0.0)
            if abs(spec.get("weight", 0) - cur) >= cfg["min_trade_pct"] or spec.get("weight", 0) == 0 and cur > 0:
                pending.append({"ticker": t, "from": cur, "to": spec.get("weight", 0), "reason": spec.get("reason", "")})
        for t, cur in weights.items():
            if t not in port.pending["targets"]:
                pending.append({"ticker": t, "from": cur, "to": 0.0, "reason": "不在目標組合"})
    return {"name": port.name, "label": cfg["portfolios"][port.name]["label"], "perf": perf, "stats": stats,
            "weights": weights, "cash_weight": port.cash / port.last_nav if port.last_nav else 1.0,
            "fills": port.fills_today, "pending": pending, "inception": port.inception}
