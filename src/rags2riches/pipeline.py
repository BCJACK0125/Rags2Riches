"""The daily pipeline.

data -> quant screen -> roll funds forward -> memory (triggers, to-dos, scoring)
-> LLM stage (debates, CIO, reflection, letter) -> AI/quant targets -> report -> email
"""

import json
import logging
import os
from datetime import date, datetime, timezone

import pandas as pd

from rags2riches import dashboard, ml
from rags2riches.agents.context import build_packs, market_pack, risk_data
from rags2riches.data.calendar import next_session_open
from rags2riches.data.prices import load_prices
from rags2riches.data.universe import load_universe
from rags2riches.fund.ai_policy import cio_targets
from rags2riches.fund.manager import quant_targets, roll_forward, summarize
from rags2riches.fund.portfolio import Portfolio
from rags2riches.letter import letter_data, month_to_report, write_letter
from rags2riches.memory import store
from rags2riches.memory.apply import apply_updates
from rags2riches.notify.email import send_markdown
from rags2riches.paths import load_config, report_dir
from rags2riches.report import write_debates, write_report, write_review
from rags2riches.research.mining import pool_scores
from rags2riches.screen.factors import compute_factors, score

log = logging.getLogger(__name__)


def _report_url(session: str) -> str | None:
    server, repo = os.getenv("GITHUB_SERVER_URL"), os.getenv("GITHUB_REPOSITORY")
    return f"{server}/{repo}/blob/main/reports/{session}/summary.md" if server and repo else None


def _forced_exits(port: Portfolio) -> dict:
    if not port.pending:
        return {}
    return {t: s for t, s in port.pending["targets"].items() if s.get("force")}


def _todo_tickers(due: list[dict], known: set[str], limit: int = 4) -> list[str]:
    """Tickers named in due to-dos: those already passed over once go first, then the longest overdue."""
    order = sorted(due, key=lambda t: (str(t.get("deferred") or "9999"), str(t.get("due") or "")))
    return list(dict.fromkeys(s for t in order for s in store.task_tickers(t, known)))[:limit]


def _debate_list(ranked: pd.DataFrame, ai: Portfolio, fired: list[dict], cfg: dict, benchmarks: list[str],
                 due: list[dict] = (), known: set[str] = frozenset()) -> list[str]:
    # Holdings first (they carry money), then what past decisions asked to revisit, then new ideas.
    # Revisits get at most half the slots so a burst of triggers cannot crowd out the screen.
    revisit = list(dict.fromkeys(_todo_tickers(due, set(known) - set(ai.shares())) + [w["ticker"] for w in fired]))
    ordered = list(ai.shares()) + revisit[:cfg["max_tickers"] // 2] + list(ranked.index[:cfg["top_screen"]]) + revisit
    seen, out = set(), []
    for t in ordered:
        if t not in seen and t not in benchmarks:
            seen.add(t)
            out.append(t)
    return out[:cfg["max_tickers"]]


def _cio_context(session, ports, close, sectors, perf, fired, watch, due, lessons, pred_stats, ranked, fund_cfg):
    ai = ports["ai"]
    weights = ai.weights(close)
    positions = []
    for _, r in ai.positions.iterrows():
        last = float(close.get(r.ticker, float("nan")))
        positions.append({"ticker": r.ticker, "sector": sectors.get(r.ticker), "weight": round(weights.get(r.ticker, 0), 4),
                          "avg_cost": round(float(r.avg_cost), 2), "last": round(last, 2),
                          "pnl_pct": round(last / float(r.avg_cost) - 1, 4), "entry_date": r.entry_date,
                          "stop": None if pd.isna(r.stop) else r.stop, "target": None if pd.isna(r.target) else r.target})
    keep = ("nav", "total_return", "bench_return", "excess_return", "max_drawdown", "sharpe")
    return {
        "date": session.isoformat(),
        "rules": {k: fund_cfg[k] for k in ("max_weight", "max_sector", "max_positions", "cost_bps")},
        "positions": positions,
        "cash_weight": round(ai.cash / ai.last_nav, 4) if ai.last_nav else 1.0,
        "performance": {name: {k: perf[name].get(k) for k in keep} for name in perf},
        "prediction_stats": pred_stats,
        "watchlist_triggered": [{k: w.get(k) for k in ("id", "ticker", "reason", "trigger_note", "added")}
                                for w in watch if w.get("status") == "triggered"],
        "watchlist_active": [{k: w.get(k) for k in ("id", "ticker", "reason", "triggers", "expires")}
                             for w in watch if w.get("status") == "active"][-30:],
        "todos_due": [{k: t.get(k) for k in ("id", "due", "task", "source")} for t in due],
        "lessons": lessons,
        "quant_top15": [{"ticker": t, "rank": int(r["rank"])} for t, r in ranked.head(15).iterrows()],
    }


def _track_record(stats: dict) -> dict | None:
    """Compact scorecard for the research manager and the reviewer; None until there is something to learn."""
    if (stats.get("resolved") or 0) < 10:
        return None
    return {"note": "hit = 相對 SPY 的方向正確；樣本期重疊且偏少，只能小幅參考"} | {
        k: stats[k] for k in ("resolved", "hit_rate", "avg_excess", "by_direction", "by_conviction", "brier") if k in stats}


def write_video_inputs(session: str, prices: dict, tickers: list[str], market: dict | None, events: dict,
                       days: int = 90) -> None:
    """Small raw inputs the daily video needs and the report does not keep (see docs/VIDEO_PLAN.md)."""
    close = prices["Close"]
    names = [t for t in dict.fromkeys(tickers) if t in close.columns]
    series = {t: [round(float(x), 2) for x in close[t].dropna().iloc[-days:]] for t in names}
    dates = [d.strftime("%Y-%m-%d") for d in close.index[-days:]]
    out = report_dir(session)
    out.mkdir(parents=True, exist_ok=True)   # nothing else has created it yet at this point
    (out / "chart_data.json").write_text(json.dumps({"dates": dates, "close": series}, ensure_ascii=False),
                                         encoding="utf-8")
    if market:
        (out / "market.json").write_text(json.dumps(market, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (out / "events.json").write_text(json.dumps(events, ensure_ascii=False, indent=1, default=str), encoding="utf-8")


def llm_backfill_status(session: date, ai: Portfolio) -> tuple[bool, str]:
    """Can the LLM stage still run for an already-processed session?

    Yes while nothing has happened since: no LLM output yet, the AI fund has not moved past the
    session and the next session has not opened. The decision is then identical to one made on
    the evening of the session, because the market has been closed the whole time.
    """
    if (report_dir(session.isoformat()) / "llm.json").exists():
        return False, "這個交易日已經執行過 LLM 階段，這次只重建報告。"
    if ai.last_nav_date != session or ai.pending:
        return False, "AI 基金已經處理到更新的交易日，或已有待執行的訂單，所以不補跑 LLM，這次只重建報告。"
    if datetime.now(timezone.utc) >= next_session_open(session):
        return False, "下一個交易日已經開盤，現在補跑 LLM 等於事後決策，所以不補跑，這次只重建報告。"
    return True, ""


def backfill_possible(session: date) -> bool:
    fund_cfg = load_config("fund")
    return llm_backfill_status(session, Portfolio.load("ai", fund_cfg["initial_cash"]))[0]


def run_daily(session: date, send_email: bool = True, use_llm: bool = True) -> dict:
    strategy, universe_cfg = load_config("strategy"), load_config("universe")
    fund_cfg, llm_cfg = load_config("fund"), load_config("llm")
    universe = load_universe()
    benchmarks = universe_cfg["benchmarks"]
    bench = fund_cfg["benchmark"]
    tickers = sorted(set(universe["ticker"]) | set(benchmarks))
    sectors = dict(zip(universe["ticker"], universe["sector"]))
    log.info("session %s, %d tickers", session, len(tickers))

    # --- Stage 0/1: data and quant screen ---
    prices = load_prices(tickers, session, strategy["history_days"])
    factors = compute_factors(prices)
    extra, extra_w, ml_info = [], {}, None
    if strategy["ml"]["enabled"]:
        ml_scores, ml_info = ml.load_scores(session, strategy["ml"]["max_age_days"])
        if ml_scores is not None:
            extra.append(ml_scores.rename(columns={"lgbm_score": "ml_lgbm", "kronos_ret_5d": "ml_kronos"}))
            ml.record(ml_info)
            used = ml.gate(ml_info, strategy["ml"])
            ml_info["used"] = list(used)
            extra_w |= used
    pool_df, pool_w = pool_scores(prices, strategy["pool"])
    if pool_df is not None:
        extra.append(pool_df)
        extra_w |= pool_w
    ranked = score(factors, strategy, exclude=benchmarks,
                   extra=pd.concat(extra, axis=1) if extra else None, extra_weights=extra_w)
    close = prices["Close"].iloc[-1]

    # --- funds: roll forward to today's close ---
    ports = {name: Portfolio.load(name, fund_cfg["initial_cash"]) for name in fund_cfg["portfolios"]}
    fresh = all([roll_forward(p, prices, session, fund_cfg) for p in ports.values()])
    ref = f"reports/{session.isoformat()}/summary.md"
    ctx = {"session": session, "ranked": ranked, "factors": factors, "universe": universe,
           "strategy": strategy, "benchmarks": benchmarks, "n_requested": len(tickers),
           "fund_cfg": fund_cfg, "llm": None, "llm_enabled": use_llm,
           "factor_weights": ranked.attrs.get("weights"), "ml_info": ml_info}
    backfill = False
    if not fresh:
        ok, reason = llm_backfill_status(session, ports["ai"])
        backfill = ok and use_llm
        if backfill:
            log.warning("session %s was processed without LLM; running the LLM stage now", session)
            ctx["backfilled"] = True
        else:
            log.warning("session %s was already processed; rebuilding the report only", session)
            ctx["llm_skipped"] = True
            ctx["llm_skip_reason"] = reason or "已用 --no-llm 關閉 LLM 階段。"
    run_llm = (fresh or backfill) and use_llm

    if fresh:
        q = ports["quant"]
        exits = _forced_exits(q)
        targets = quant_targets(q, ranked, session, fund_cfg, sectors)
        if targets is not None:
            targets.update(exits)
            q.set_targets(session, targets, ref)

    # --- memory ---
    watch, todos = store.load_watchlist(), store.load_todos()
    preds, lessons = store.load_predictions(), store.recent_lessons()
    fired, newly = [], None
    if fresh:
        fired = store.check_triggers(watch, close, session)
        preds, newly = store.resolve_predictions(preds, prices["Close"], bench)
    elif backfill:   # the first pass already recorded these; hand them to the LLM stage now
        fired = [w for w in watch if w.get("status") == "triggered" and w.get("triggered") == session.isoformat()]
        newly = preds[(preds["status"] == "resolved") & (preds["resolve_date"].astype(str) == session.isoformat())]
    due = store.due_todos(todos, session)
    perf = {name: summarize(p, fund_cfg, close)["perf"] for name, p in ports.items()}

    # --- Stage 2/3: LLM ---
    if run_llm:
        from rags2riches.llm.runner import run_llm_stage
        ai = ports["ai"]
        names = _debate_list(ranked, ai, fired, llm_cfg["debate"], benchmarks, due, set(ranked.index))
        packs = build_packs(names, prices, ranked, llm_cfg["debate"]["news_days"], session, sectors)
        month = month_to_report(ai, session)
        bundle = {
            "session": session.isoformat(), "lang": llm_cfg["output_language"],
            "debate": {k: llm_cfg["debate"][k] for k in ("rounds", "parallel", "manager_samples", "repeat_reserve_usd")},
            "packs": packs,
            "memory": {t: m for t in packs if (m := store.ticker_memory(t, preds, watch, lessons))},
            "cio": _cio_context(session, ports, close, sectors, perf, fired, watch, due, lessons,
                                store.prediction_stats(preds), ranked, fund_cfg),
            "reflect": (newly[newly["source"] == "manager"][
                            ["date", "ticker", "rating", "conviction", "horizon_days", "thesis", "return",
                             "bench_return", "excess_return", "hit"]].to_dict("records")
                        if newly is not None and len(newly) else []),
            "track_record": _track_record(store.prediction_stats(preds)),
            "letter": letter_data(ports, month, preds) if month else None,
            "agents": llm_cfg["agents"],
            "market": market_pack(prices, factors, sectors, benchmarks, session) if llm_cfg["agents"]["macro"] else None,
            "risk_data": risk_data(prices, names + list(ai.shares()) + fund_cfg["core_etfs"], sectors,
                                   fund_cfg["core_etfs"], bench),
        }
        out = run_llm_stage(bundle, llm_cfg)
        if out.get("failed"):
            ctx["llm_diagnostics"] = out["diagnostics"]
            log.warning("LLM stage failed: %s", out["diagnostics"])
            out = None
        ctx["llm"] = out
        ctx["market"] = bundle["market"]
        try:
            held = list(ai.shares()) + fund_cfg["core_etfs"] + [bench, "QQQ"]
            write_video_inputs(session.isoformat(), prices, names + held, bundle["market"],
                               {"fired": fired, "due": due,
                                "resolved": (newly.to_dict("records") if newly is not None and len(newly) else [])})
        except Exception as e:   # the video inputs must never break the daily run
            log.warning("video inputs not written: %s", e)
        if out:
            write_debates(session.isoformat(), out["debates"])
            write_review(session.isoformat(), out.get("review"), out.get("cio_draft"),
                         (out.get("review") or {}).get("final"))
            preds = store.add_predictions(preds, out["debates"], session)
            ai = ports["ai"]
            if out.get("cio"):
                targets = cio_targets(out["cio"], out["debates"], ai, close, sectors, fund_cfg)
                targets.update(_forced_exits(ai))
                ai.set_targets(session, targets, ref)
            changes = apply_updates(out, watch, todos, session, close, set(ranked.index))
            ctx["memory_changes"] = changes
            (report_dir(session.isoformat()) / "llm.json").write_text(json.dumps(
                {k: out.get(k) for k in ("backend", "usage", "errors", "cio", "cio_draft", "lessons", "macro")}
                | {"portfolio_review": {k: (out.get("review") or {}).get(k) for k in ("diag", "diag_final", "reviews")},
                   "verdicts": {t: {"verdict": d["verdict"], "risk": d["risk"], "panel": d.get("panel")}
                                for t, d in out["debates"].items()}},
                indent=2, ensure_ascii=False, default=str), encoding="utf-8")
            (report_dir(session.isoformat()) / "usage.json").write_text(json.dumps(
                {"summary": out["usage"], "calls": out.get("usage_detail", [])}, indent=2, default=str),
                encoding="utf-8")
        if month:
            labels = {n: c["label"] for n, c in fund_cfg["portfolios"].items()}
            write_letter(month, bundle["letter"], (out or {}).get("letter"), labels)

    ctx["memory_view"] = {"fired": fired, "due": due, "changes": ctx.get("memory_changes"),
                          "pred_stats": store.prediction_stats(preds), "resolved": newly}
    if fresh or backfill:
        for p in ports.values():
            p.save()
        store.save_watchlist(watch)
        store.save_todos(todos)
        store.save_predictions(preds)
    ctx["funds"] = [summarize(p, fund_cfg, close) for p in ports.values()]

    md = write_report(ctx)
    try:
        dashboard.update(ctx, {name: p.nav for name, p in ports.items()})
    except Exception as e:   # the dashboard must never break the daily run
        log.warning("dashboard update failed: %s", e)
    (report_dir(session.isoformat()) / "funds.json").write_text(
        json.dumps(ctx["funds"], indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    log.info("report written: %s", ref)
    if send_email:
        send_markdown(f"[Rags2Riches] 美股每日報告 {session}", md, _report_url(session.isoformat()))
    return ctx
