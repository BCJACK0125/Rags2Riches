"""The LLM stage: macro view -> per-ticker debates (+ second opinion, shadow panel) -> CIO
-> portfolio risk committee -> CIO revision -> reflection -> monthly letter.

Input and output are plain JSON-able dicts and only the standard library is used, so the same code
runs in GitHub Actions against an API, or inside a GPU kernel against a local model.
"""

import json
import logging
import math
import re
from concurrent.futures import ThreadPoolExecutor

from rags2riches.agents import prompts
from rags2riches.llm.client import BudgetExceeded, LLMClient, LLMUnavailable

log = logging.getLogger(__name__)

RATINGS = ("strong_buy", "buy", "hold", "sell", "avoid")
DIRECTION = {"strong_buy": 1, "buy": 1, "hold": 0, "sell": -1, "avoid": -1}
PANEL_SCORE = {"buy": 1, "hold": 0, "avoid": -1}
PERSONAS = ("buffett", "lynch", "druckenmiller", "burry")
STANCES = {"aggressive": "積極派", "conservative": "保守派", "neutral": "中立派"}
SOFT = (BudgetExceeded, LLMUnavailable, ValueError, KeyError, TypeError)   # optional agents may fail


def _msgs(system: str, user: str, bundle: dict, **extra) -> list[dict]:
    return [{"role": "system", "content": system.format(lang=bundle["lang"], session=bundle["session"], **extra)},
            {"role": "user", "content": user}]


def _dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1, default=str)


def _num(x, lo=None, hi=None):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if math.isnan(x):
        return None
    if lo is not None:
        x = max(lo, x)
    if hi is not None:
        x = min(hi, x)
    return x


def _clean_verdict(v: dict, last: float) -> dict:
    v["rating"] = v.get("rating") if v.get("rating") in RATINGS else "hold"
    v["conviction"] = int(_num(v.get("conviction"), 1, 5) or 3)
    v["p_outperform"] = p = _num(v.get("p_outperform"), 0.01, 0.99)
    # A directional call must agree with the model's own probability of beating SPY.
    if p is not None and ((DIRECTION[v["rating"]] > 0 and p < 0.55) or (DIRECTION[v["rating"]] < 0 and p > 0.45)):
        v["stated_rating"], v["rating"] = v["rating"], "hold"
        v["conviction"] = min(v["conviction"], 2)
    v["horizon_days"] = int(_num(v.get("horizon_days"), 5, 63) or 21)
    tp, sp = _num(v.get("target_price")), _num(v.get("stop_price"))
    for k in ("key_points", "key_risks"):   # the fund's own record is already in p_outperform; do not count it twice
        if isinstance(v.get(k), list):
            v[k] = [x for x in v[k] if not re.search("命中率|勝率", str(x))]
    # Reject numbers that are clearly off (e.g. a different share class or a typo).
    v["target_price"] = tp if tp and 0.3 * last < tp < 3 * last else None
    v["stop_price"] = sp if sp and 0.3 * last < sp < last else None
    return v


def median_verdict(votes: list[dict]) -> dict:
    """The complete verdict whose probability is the median, so target, stop and thesis still belong together.
    With two votes, the one closer to 0.5. `votes` records every probability for the reports."""
    rated = sorted((v for v in votes if v.get("p_outperform") is not None), key=lambda v: v["p_outperform"])
    if not rated:
        return votes[0]
    if len(rated) % 2:
        pick = rated[len(rated) // 2]
    else:
        pick = min(rated[len(rated) // 2 - 1:len(rated) // 2 + 1], key=lambda v: abs(v["p_outperform"] - 0.5))
    return pick | {"votes": [v["p_outperform"] for v in rated]}


def _manager(llm: LLMClient, bundle: dict, t: str, user: str, last: float) -> dict:
    """One required verdict plus optional repeats. A single run moves by several points on the same evidence,
    enough to cross a rating threshold. Repeats are skipped when the money left is needed for the CIO."""
    msgs = _msgs(prompts.MANAGER, user, bundle)

    def ask(extra: bool) -> dict:
        kw = {"agent": "manager_repeat", "optional": True} if extra else {"agent": "manager"}
        return _clean_verdict(llm.chat_json(msgs, tier="deep", ticker=t, **kw), last)

    def repeat(_) -> dict | None:
        try:
            return ask(True)
        except (*SOFT, AttributeError) as e:
            log.info("repeat verdict for %s failed: %s", t, e)
            return None

    extra = bundle["debate"].get("manager_samples", 1) - 1
    if extra < 1 or llm.remaining < bundle["debate"].get("repeat_reserve_usd", 0):
        return ask(False)
    with ThreadPoolExecutor(max_workers=extra) as pool:
        repeats = [pool.submit(repeat, i) for i in range(extra)]
        first = ask(False)
        return median_verdict([first] + [v for f in repeats if (v := f.result())])


def reconcile(v1: dict, v2: dict) -> None:
    """Fold an independent second opinion into the research manager's verdict (in place)."""
    # sell and avoid both mean "will lag SPY", so they agree; only the direction is compared.
    s1, s2 = DIRECTION[v1["rating"]], DIRECTION[v2["rating"]]
    v1["second_opinion"] = {k: v2.get(k) for k in ("rating", "conviction", "thesis", "target_price", "p_outperform")}
    if s1 * s2 < 0:
        v1["agreement"] = "conflict"
        v1["original_rating"] = v1["rating"]
        v1["rating"], v1["conviction"] = "hold", min(v1["conviction"], 2)
    elif s1 != s2:
        v1["agreement"] = "partial"
        v1["conviction"] = max(1, v1["conviction"] - 1)
    else:
        v1["agreement"] = "agree"


# ------------------------------------------------------------------ optional agents
def _macro(llm: LLMClient, bundle: dict) -> str | None:
    if not (bundle["agents"].get("macro") and bundle.get("market")):
        return None
    try:
        return llm.chat(_msgs(prompts.MACRO, f"市場資料：\n{_dump(bundle['market'])}", bundle), agent="macro",
                        optional=True)
    except SOFT as e:
        log.warning("macro agent failed: %s", e)
        return None


def _panel(llm: LLMClient, bundle: dict, t: str, reports: str) -> dict | None:
    try:
        res = llm.chat_json(_msgs(prompts.PANEL, reports, bundle), tier="panel", agent="panel", ticker=t, optional=True)
    except SOFT as e:
        log.info("panel for %s failed: %s", t, e)
        return None
    out = {}
    for name in PERSONAS:
        r = res.get(name) or {}
        rating = r.get("rating") if r.get("rating") in PANEL_SCORE else "hold"
        out[name] = {"rating": rating, "note": str(r.get("note", ""))[:160]}
    out["score"] = round(sum(PANEL_SCORE[out[n]["rating"]] for n in PERSONAS) / len(PERSONAS), 2)
    return out


def debate_ticker(llm: LLMClient, bundle: dict, t: str, macro: str | None = None) -> dict:
    agents = bundle["agents"]
    pack = bundle["packs"][t]
    memory = bundle.get("memory", {}).get(t, {})
    last = pack["technical"]["last_close"]
    s: dict[str, str] = {}
    relative = pack.get("relative") or {}
    s["technical"] = llm.chat(_msgs(prompts.TECHNICAL, f"{t} 技術資料：\n{_dump(pack['technical'])}\n"
                                    f"relative（相對 SPY 與同產業）：{_dump(relative)}\n"
                                    f"量化初篩：{_dump(pack['screen'])}", bundle), agent="technical", ticker=t)
    s["fundamental"] = llm.chat(_msgs(prompts.FUNDAMENTAL, f"{t} 基本面資料：\n{_dump(pack['fundamentals'])}",
                                      bundle), agent="fundamental", ticker=t)
    s["news"] = llm.chat(_msgs(prompts.NEWS, f"{t} 近期新聞：\n{_dump(pack['news'])}", bundle),
                         agent="news", ticker=t)
    reports = (f"# {t}（收盤 {last}）\n\n## 技術分析師\n{s['technical']}\n\n## 基本面分析師\n{s['fundamental']}"
               f"\n\n## 新聞分析師\n{s['news']}")
    if relative:
        reports += f"\n\n## 相對強弱（relative）\n{_dump(relative)}"
    if memory:
        reports += f"\n\n## 基金記憶（過去對這檔的看法、持倉與教訓）\n{_dump(memory)}"
    debate = ""
    for r in range(bundle["debate"]["rounds"]):
        bull = llm.chat(_msgs(prompts.BULL, f"{reports}\n\n# 辯論紀錄\n{debate or '（尚無）'}", bundle),
                        agent="bull", ticker=t)
        debate += f"\n\n### 第 {r + 1} 輪 多方\n{bull}"
        bear = llm.chat(_msgs(prompts.BEAR, f"{reports}\n\n# 辯論紀錄\n{debate}", bundle), agent="bear", ticker=t)
        debate += f"\n\n### 第 {r + 1} 輪 空方\n{bear}"
    s["debate"] = debate.strip()

    # The debaters argue without the macro view: it is the same for every stock and used to drown out
    # company evidence. The manager sees it for beta and sector tilt, the risk manager for sizing.
    macro_note = f"\n\n## 市場環境（總經分析師；對所有股票都相同）\n{macro}" if macro else ""
    track = bundle.get("track_record")
    track_note = f"\n\n## 本基金過去預測的成績\n{_dump(track)}" if track else ""
    manager_user = f"{reports}{macro_note}{track_note}\n\n# 多空辯論\n{debate}"
    verdict = _manager(llm, bundle, t, manager_user, last)
    if agents.get("second_opinion"):
        try:   # another model family, same evidence, no sight of the first verdict
            second = _clean_verdict(llm.chat_json(_msgs(prompts.MANAGER, manager_user, bundle), tier="second",
                                                  agent="second_opinion", ticker=t,
                                                  optional=True), last)
            reconcile(verdict, second)
        except SOFT as e:
            log.info("second opinion for %s failed: %s", t, e)
    panel = _panel(llm, bundle, t, reports + macro_note) if agents.get("personas") else None

    second_note = ""
    if verdict.get("second_opinion"):
        so = verdict["second_opinion"]
        second_note = f"\n二審（另一個獨立模型）：{so['rating']}（信心 {so['conviction']}），一致性 {verdict['agreement']}"
    risk = llm.chat_json(_msgs(prompts.RISK, f"{t} 研究結論：\n{_dump(verdict)}{second_note}\n\n技術與波動：\n"
                               f"{_dump({k: pack['technical'][k] for k in ('last_close', 'atr14', 'atr14_pct', 'vol_60d_annual')})}\n"
                               f"60 日 Beta：{relative.get('beta_60d')}；產業：{pack['fundamentals'].get('sector')}；"
                               f"下次財報：{pack['fundamentals'].get('next_earnings')}{macro_note}",
                               bundle), agent="risk", ticker=t)
    risk["max_weight"] = _num(risk.get("max_weight"), 0, 0.10) or 0.0
    if DIRECTION[verdict["rating"]] < 0:   # expected to lag SPY: never hold it in a long-only fund
        risk["max_weight"] = 0.0
    if verdict.get("agreement") == "partial":
        risk["max_weight"] = min(risk["max_weight"], 0.05)
    risk["approved"] = bool(risk.get("approved")) and risk["max_weight"] > 0
    stop = _num(risk.get("stop_price"))
    risk["stop_price"] = stop if stop and 0.3 * last < stop < last else verdict.get("stop_price")
    return {"ticker": t, "close": last, "sections": s, "verdict": verdict, "risk": risk, "panel": panel}


def _verdict_brief(d: dict, pack: dict) -> dict:
    v, r = d["verdict"], d["risk"]
    return {"ticker": d["ticker"], "sector": pack["fundamentals"].get("sector"),
            "close": pack["technical"]["last_close"], "rating": v["rating"], "conviction": v["conviction"],
            "p_outperform": v.get("p_outperform"), "p_votes": v.get("votes"), "horizon_days": v["horizon_days"], "target": v.get("target_price"), "stop": r.get("stop_price"),
            "thesis": v.get("thesis"), "risks": v.get("key_risks"), "risk_approved": r["approved"],
            "risk_max_weight": r["max_weight"], "risk_notes": r.get("notes"),
            "agreement": v.get("agreement"), "second_opinion_rating": (v.get("second_opinion") or {}).get("rating"),
            "panel_score": (d.get("panel") or {}).get("score")}


# ------------------------------------------------------------------ portfolio risk committee
def portfolio_diagnostics(weights: dict[str, float], risk: dict, current: dict[str, float]) -> dict:
    """Concentration, beta, correlation and volatility of a target portfolio (standard library only)."""
    sector, beta, vol, corr = (risk.get(k) or {} for k in ("sector", "beta", "vol", "corr"))
    etfs = set(risk.get("etfs") or [])
    weights = {t: w for t, w in weights.items() if w > 0}
    by_sector: dict[str, float] = {}
    for t, w in weights.items():
        key = "ETF" if t in etfs else (sector.get(t) or "Unknown")
        by_sector[key] = by_sector.get(key, 0.0) + w
    stocks = {t: w for t, w in weights.items() if t not in etfs}
    names = list(stocks)
    num = den = 0.0
    for i, a in enumerate(names):
        for b in names[i + 1:]:
            c = (corr.get(a) or {}).get(b)
            if c is not None:
                num += stocks[a] * stocks[b] * c
                den += stocks[a] * stocks[b]
    var = 0.0
    for a, wa in weights.items():
        for b, wb in weights.items():
            sa, sb = vol.get(a), vol.get(b)
            if sa is None or sb is None:
                continue
            rho = 1.0 if a == b else (corr.get(a) or {}).get(b, 0.5)
            var += wa * wb * sa * sb * rho
    return {
        "gross": round(sum(weights.values()), 3), "cash": round(1 - sum(weights.values()), 3),
        "n_positions": len(weights),
        "sector_weights": {k: round(v, 3) for k, v in sorted(by_sector.items(), key=lambda kv: -kv[1])},
        "top3_stock_weight": round(sum(sorted(stocks.values(), reverse=True)[:3]), 3),
        "weighted_beta": round(sum(w * (beta.get(t) if beta.get(t) is not None else 1.0) for t, w in weights.items()), 2),
        "avg_pairwise_corr": round(num / den, 2) if den else None,
        "est_annual_vol": round(math.sqrt(max(var, 0.0)), 3),
        "turnover": round(sum(abs(weights.get(t, 0) - current.get(t, 0)) for t in set(weights) | set(current)) / 2, 3),
    }


def _weights(cio: dict) -> dict[str, float]:
    out = {}
    for x in cio.get("target_portfolio") or []:
        w = _num(x.get("weight"))
        if x.get("ticker") and w and w > 0:
            out[str(x["ticker"]).upper()] = w
    return out


def review_portfolio(llm: LLMClient, bundle: dict, draft: dict, briefs: list[dict], macro: str | None) -> dict:
    """Three-stance risk committee, then the CIO decides what to change. Returns the review artefacts."""
    current = {p["ticker"]: p["weight"] for p in bundle["cio"]["positions"]}
    diag = portfolio_diagnostics(_weights(draft), bundle.get("risk_data") or {}, current)
    material = (f"# 目標組合初稿\n{_dump(draft.get('target_portfolio'))}\n\n# 組合風險診斷\n{_dump(diag)}\n\n"
                f"# 市場環境\n{macro or '（無）'}\n\n# 各檔研究結論\n{_dump(briefs)}")
    reviews = {}
    for key, zh in STANCES.items():
        try:
            reviews[key] = llm.chat(_msgs(prompts.REVIEW, material, bundle, stance=zh), agent=f"review_{key}", optional=True)
        except SOFT as e:
            log.info("review %s failed: %s", key, e)
    final = None
    if reviews:
        text = "\n\n".join(f"## {STANCES[k]}\n{v}" for k, v in reviews.items())
        revised = llm.chat_json(_msgs(prompts.CIO_REVISE, f"# CIO 初稿（完整 JSON）\n{_dump(draft)}\n\n"
                                      f"# 組合風險診斷\n{_dump(diag)}\n\n# 風險委員會意見\n{text}\n\n"
                                      f"# 市場環境\n{macro or '（無）'}\n\n# 各檔研究結論\n{_dump(briefs)}", bundle),
                                tier="deep", agent="cio_final", max_tokens=8000, optional=True)
        if _weights(revised) or not _weights(draft):   # an empty book is only accepted if the draft was empty
            final = {**draft, **{k: v for k, v in revised.items() if v is not None}}
    return {"diag": diag, "reviews": reviews, "final": final,
            "diag_final": portfolio_diagnostics(_weights(final), bundle.get("risk_data") or {}, current) if final else None}


# ------------------------------------------------------------------ the stage
def run_stage(bundle: dict, llm: LLMClient) -> dict:
    bundle.setdefault("agents", {})
    out = {"debates": {}, "errors": {}, "cio": None, "lessons": [], "letter": None, "macro": None, "review": None}
    out["macro"] = macro = _macro(llm, bundle)

    def one(t):
        try:
            return t, debate_ticker(llm, bundle, t, macro), None
        except (BudgetExceeded, LLMUnavailable, ValueError, KeyError) as e:
            log.warning("debate %s failed: %s", t, e)
            return t, None, f"{type(e).__name__}: {e}"

    with ThreadPoolExecutor(max_workers=bundle["debate"]["parallel"]) as pool:
        for t, result, err in pool.map(one, list(bundle["packs"])):
            if result:
                out["debates"][t] = result
            else:
                out["errors"][t] = err

    if out["debates"] or bundle["cio"]["positions"]:
        briefs = [_verdict_brief(d, bundle["packs"][t]) for t, d in out["debates"].items()]
        try:
            draft = llm.chat_json(_msgs(prompts.CIO, f"# 市場環境\n{macro or '（無）'}\n\n# 今日研究結論\n{_dump(briefs)}"
                                        f"\n\n# 基金狀態與記憶\n{_dump(bundle['cio'])}", bundle),
                                  tier="deep", agent="cio", max_tokens=8000)
            out["cio"] = draft
            if bundle["agents"].get("portfolio_review") and _weights(draft):
                try:
                    review = review_portfolio(llm, bundle, draft, briefs, macro)
                    out["review"] = review
                    if review["final"]:
                        out["cio_draft"], out["cio"] = draft, review["final"]
                except SOFT as e:
                    out["errors"]["portfolio_review"] = f"{type(e).__name__}: {e}"
        except (BudgetExceeded, LLMUnavailable, ValueError) as e:
            out["errors"]["cio"] = f"{type(e).__name__}: {e}"

    if bundle.get("reflect"):
        try:
            res = llm.chat_json(_msgs(prompts.REFLECT, f"# 今天到期的預測\n{_dump(bundle['reflect'])}\n\n"
                                       f"# 累積命中統計\n{_dump(bundle.get('track_record') or {})}\n\n"
                                       f"# 既有教訓\n{_dump(bundle['cio'].get('lessons') or [])}", bundle), tier="deep", agent="reflect")
            out["lessons"] = [str(x) for x in res.get("lessons") or [] if str(x).strip()][:2]
        except (BudgetExceeded, LLMUnavailable, ValueError) as e:
            out["errors"]["reflect"] = f"{type(e).__name__}: {e}"

    if bundle.get("letter"):
        try:
            out["letter"] = llm.chat(_msgs(prompts.LETTER, _dump(bundle["letter"]), bundle), tier="deep", agent="letter")
        except (BudgetExceeded, LLMUnavailable) as e:
            out["errors"]["letter"] = f"{type(e).__name__}: {e}"

    out["usage"] = llm.summary()
    out["usage_detail"] = llm.usage
    return out
