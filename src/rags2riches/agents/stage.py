"""The LLM stage: per-ticker debates -> CIO -> reflection -> monthly letter.

Input and output are plain JSON-able dicts so the same code runs in GitHub
Actions against an API, or inside a GPU kernel against a local model.
"""

import json
import logging
from concurrent.futures import ThreadPoolExecutor

from rags2riches.agents import prompts
from rags2riches.llm.client import BudgetExceeded, LLMClient, LLMUnavailable

log = logging.getLogger(__name__)

RATINGS = ("strong_buy", "buy", "hold", "sell", "avoid")


def _msgs(system: str, user: str, bundle: dict) -> list[dict]:
    return [{"role": "system", "content": system.format(lang=bundle["lang"], session=bundle["session"])},
            {"role": "user", "content": user}]


def _dump(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, indent=1, default=str)


def _num(x, lo=None, hi=None):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    if lo is not None:
        x = max(lo, x)
    if hi is not None:
        x = min(hi, x)
    return x


def _clean_verdict(v: dict, last: float) -> dict:
    v["rating"] = v.get("rating") if v.get("rating") in RATINGS else "hold"
    v["conviction"] = int(_num(v.get("conviction"), 1, 5) or 3)
    v["horizon_days"] = int(_num(v.get("horizon_days"), 5, 63) or 21)
    tp, sp = _num(v.get("target_price")), _num(v.get("stop_price"))
    # Reject numbers that are clearly off (e.g. a different share class or a typo).
    v["target_price"] = tp if tp and 0.3 * last < tp < 3 * last else None
    v["stop_price"] = sp if sp and 0.3 * last < sp < last else None
    return v


def debate_ticker(llm: LLMClient, bundle: dict, t: str) -> dict:
    pack = bundle["packs"][t]
    memory = bundle.get("memory", {}).get(t, {})
    last = pack["technical"]["last_close"]
    s: dict[str, str] = {}
    s["technical"] = llm.chat(_msgs(prompts.TECHNICAL, f"{t} 技術資料：\n{_dump(pack['technical'])}\n"
                                    f"量化初篩：{_dump(pack['screen'])}", bundle), agent="technical", ticker=t)
    s["fundamental"] = llm.chat(_msgs(prompts.FUNDAMENTAL, f"{t} 基本面資料：\n{_dump(pack['fundamentals'])}",
                                      bundle), agent="fundamental", ticker=t)
    s["news"] = llm.chat(_msgs(prompts.NEWS, f"{t} 近期新聞：\n{_dump(pack['news'])}", bundle),
                         agent="news", ticker=t)
    reports = (f"# {t}（收盤 {last}）\n\n## 技術分析師\n{s['technical']}\n\n## 基本面分析師\n{s['fundamental']}"
               f"\n\n## 新聞分析師\n{s['news']}")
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
    verdict = llm.chat_json(_msgs(prompts.MANAGER, f"{reports}\n\n# 多空辯論\n{debate}", bundle),
                            tier="deep", agent="manager", ticker=t)
    verdict = _clean_verdict(verdict, last)
    risk = llm.chat_json(_msgs(prompts.RISK, f"{t} 研究結論：\n{_dump(verdict)}\n\n技術與波動：\n"
                               f"{_dump({k: pack['technical'][k] for k in ('last_close', 'atr14', 'atr14_pct', 'vol_60d_annual')})}\n"
                               f"產業：{pack['fundamentals'].get('sector')}；下次財報：{pack['fundamentals'].get('next_earnings')}",
                               bundle), agent="risk", ticker=t)
    risk["max_weight"] = _num(risk.get("max_weight"), 0, 0.10) or 0.0
    risk["approved"] = bool(risk.get("approved")) and risk["max_weight"] > 0
    stop = _num(risk.get("stop_price"))
    risk["stop_price"] = stop if stop and 0.3 * last < stop < last else verdict.get("stop_price")
    return {"ticker": t, "close": last, "sections": s, "verdict": verdict, "risk": risk}


def _verdict_brief(d: dict, pack: dict) -> dict:
    v, r = d["verdict"], d["risk"]
    return {"ticker": d["ticker"], "sector": pack["fundamentals"].get("sector"),
            "close": pack["technical"]["last_close"], "rating": v["rating"], "conviction": v["conviction"],
            "horizon_days": v["horizon_days"], "target": v.get("target_price"), "stop": r.get("stop_price"),
            "thesis": v.get("thesis"), "risks": v.get("key_risks"), "risk_approved": r["approved"],
            "risk_max_weight": r["max_weight"], "risk_notes": r.get("notes")}


def run_stage(bundle: dict, llm: LLMClient) -> dict:
    out = {"debates": {}, "errors": {}, "cio": None, "lessons": [], "letter": None}
    tickers = list(bundle["packs"])

    def one(t):
        try:
            return t, debate_ticker(llm, bundle, t), None
        except (BudgetExceeded, LLMUnavailable, ValueError, KeyError) as e:
            log.warning("debate %s failed: %s", t, e)
            return t, None, f"{type(e).__name__}: {e}"

    with ThreadPoolExecutor(max_workers=bundle["debate"]["parallel"]) as pool:
        for t, result, err in pool.map(one, tickers):
            if result:
                out["debates"][t] = result
            else:
                out["errors"][t] = err

    if out["debates"] or bundle["cio"]["positions"]:
        briefs = [_verdict_brief(d, bundle["packs"][t]) for t, d in out["debates"].items()]
        try:
            out["cio"] = llm.chat_json(_msgs(prompts.CIO, f"# 今日研究結論\n{_dump(briefs)}\n\n# 基金狀態與記憶\n"
                                             f"{_dump(bundle['cio'])}", bundle),
                                       tier="deep", agent="cio", max_tokens=8000)
        except (BudgetExceeded, LLMUnavailable, ValueError) as e:
            out["errors"]["cio"] = f"{type(e).__name__}: {e}"

    if bundle.get("reflect"):
        try:
            res = llm.chat_json(_msgs(prompts.REFLECT, _dump(bundle["reflect"]), bundle), tier="deep", agent="reflect")
            out["lessons"] = [str(x) for x in res.get("lessons", [])][:3]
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
