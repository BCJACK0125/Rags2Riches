"""The daily pipeline: data -> quant screen -> funds -> report -> email."""

import json
import logging
import os
from datetime import date

from rags2riches.data.prices import load_prices
from rags2riches.data.universe import load_universe
from rags2riches.fund.manager import quant_targets, roll_forward, summarize
from rags2riches.fund.portfolio import Portfolio
from rags2riches.notify.email import send_markdown
from rags2riches.paths import load_config, report_dir
from rags2riches.report import write_report
from rags2riches.screen.factors import compute_factors, score

log = logging.getLogger(__name__)


def _report_url(session: str) -> str | None:
    server, repo = os.getenv("GITHUB_SERVER_URL"), os.getenv("GITHUB_REPOSITORY")
    return f"{server}/{repo}/blob/main/reports/{session}/summary.md" if server and repo else None


def _forced_exits(port: Portfolio) -> dict:
    if not port.pending:
        return {}
    return {t: s for t, s in port.pending["targets"].items() if s.get("force")}


def run_daily(session: date, send_email: bool = True) -> dict:
    strategy, universe_cfg, fund_cfg = load_config("strategy"), load_config("universe"), load_config("fund")
    universe = load_universe()
    benchmarks = universe_cfg["benchmarks"]
    tickers = sorted(set(universe["ticker"]) | set(benchmarks))
    sectors = dict(zip(universe["ticker"], universe["sector"]))
    log.info("session %s, %d tickers", session, len(tickers))

    prices = load_prices(tickers, session, strategy["history_days"])
    factors = compute_factors(prices)
    ranked = score(factors, strategy, exclude=benchmarks)
    close = prices["Close"].iloc[-1]

    # --- funds: roll forward to today's close ---
    ports = {name: Portfolio.load(name, fund_cfg["initial_cash"]) for name in fund_cfg["portfolios"]}
    rolled = {name: roll_forward(p, prices, session, fund_cfg) for name, p in ports.items()}
    fresh = all(rolled.values())   # False when today's session was already processed
    ref = f"reports/{session.isoformat()}/summary.md"

    if fresh:
        q = ports["quant"]
        exits = _forced_exits(q)
        targets = quant_targets(q, ranked, session, fund_cfg, sectors)
        if targets is not None:
            targets.update(exits)
            q.set_targets(session, targets, ref)

    ctx = {"session": session, "ranked": ranked, "factors": factors, "universe": universe,
           "strategy": strategy, "benchmarks": benchmarks, "n_requested": len(tickers),
           "fund_cfg": fund_cfg, "llm": None}

    if fresh:
        for p in ports.values():
            p.save()
    ctx["funds"] = [summarize(p, fund_cfg, close) for p in ports.values()]

    md = write_report(ctx)
    log.info("report written: %s", ref)
    if send_email:
        send_markdown(f"[Rags2Riches] 美股每日報告 {session}", md, _report_url(session.isoformat()))
    (report_dir(session.isoformat()) / "funds.json").write_text(
        json.dumps(ctx["funds"], indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    return ctx
