"""Build storyboard.json for one session from the files the daily run already wrote (deterministic, no LLM).

The storyboard is the only interface between data, narration, speech and the Remotion project:
scenes carry `visual` data for the pictures and `lines` (speaker, text) for the voice-over.
The lines made here are the template narration; the editor agent may rewrite them (video/narrate.py),
but this version is what the video falls back to, so it must be complete on its own.
"""

import json
import math
import re
from pathlib import Path

import pandas as pd

from rags2riches.data.universe import load_universe
from rags2riches.paths import REPORTS, ROOT, load_config

VERSION = 1
RATING_ZH = {"buy": "買進", "hold": "持有觀望", "sell": "賣出", "avoid": "避開"}
AGREE_ZH = {"agree": "一致", "partial": "部分分歧", "conflict": "意見相反"}
PERSONAS = {"buffett": "巴菲特", "lynch": "林區", "druckenmiller": "德魯肯米勒", "burry": "貝瑞"}
PANEL_ZH = {"buy": "買進", "hold": "觀望", "avoid": "避開"}


def _read(path: Path, default=None):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else default


def _pct(x, signed=False, digits=1) -> str:
    return "—" if x is None else f"{x * 100:{'+' if signed else ''}.{digits}f}%"


def _money(x) -> str:
    return "—" if x is None else f"{x:,.0f}"


def first_sentence(text: str, limit: int = 60) -> str:
    """First usable sentence of a paragraph, with markdown stripped and cut at a clause boundary."""
    text = re.sub(r"[*_`#>]|\[(.*?)\]\(.*?\)", r"\1", text or "")
    text = re.sub(r"^\s*(\d+[.、]|[-•])\s*", "", text.strip())
    for part in re.split(r"(?<=[。！？])", text):
        part = part.strip()
        if len(part) >= 8:
            text = part
            break
    if len(text) <= limit:
        return text
    cut = max(text.rfind(c, 0, limit) for c in "，、；")
    return (text[:cut] if cut > limit // 2 else text[:limit]).rstrip("，、；") + "。"


def parse_debate(path: Path) -> dict:
    """Bull / bear rounds and the three analyst conclusions from reports/<date>/debate/<T>.md."""
    if not path.exists():
        return {}
    md = path.read_text(encoding="utf-8")
    rounds = [(m.group(1), m.group(2), m.group(3).strip()) for m in
              re.finditer(r"### 第 (\d+) 輪 (多方|空方)\n(.*?)(?=\n### |\Z)", md, re.S)]
    analysts = {}
    for key, title in (("technical", "技術分析師"), ("fundamental", "基本面分析師"), ("news", "新聞分析師")):
        m = re.search(rf"## {title}\n(.*?)(?=\n## |\Z)", md, re.S)
        if m:
            tail = re.findall(r"結論[：:]\s*(.+)", m.group(1))
            analysts[key] = (tail[-1] if tail else first_sentence(m.group(1))).strip()
    return {"rounds": [{"round": int(r), "side": "bull" if s == "多方" else "bear", "text": t} for r, s, t in rounds],
            "analysts": analysts}


def pick_focus(verdicts: dict, held: set[str], fired: set[str], limit: int = 3) -> list[str]:
    def interest(item):
        t, d = item
        v, p = d["verdict"], d.get("panel") or {}
        return (3 * (t in held) + 2 * (t in fired) + (v["rating"] in ("buy", "sell")) + (v.get("agreement") != "agree")
                + abs(p.get("score") or 0) + v.get("conviction", 0) / 5)
    return [t for t, _ in sorted(verdicts.items(), key=interest, reverse=True)[:limit]]


def significance(session: str, llm: dict | None, funds: list[dict], market: dict | None, events: dict) -> dict:
    """Is today worth a video? (the user asked for notable days only)"""
    reasons = []
    ai = next((f for f in funds if f["name"] == "ai"), None)
    if ai and ai["perf"].get("days", 0) <= 1:
        reasons.append("基金首個交易日")
    if ai and (ai.get("fills") or ai.get("pending")):
        reasons.append("AI 基金有交易")
    if events.get("fired"):
        reasons.append("觀察名單觸發：" + "、".join(w.get("ticker", "?") for w in events["fired"]))
    review = (llm or {}).get("portfolio_review") or {}
    draft, final = (llm or {}).get("cio_draft"), (llm or {}).get("cio")
    if draft and final and review.get("diag"):
        a = {x["ticker"]: x.get("weight") for x in draft.get("target_portfolio") or []}
        b = {x["ticker"]: x.get("weight") for x in final.get("target_portfolio") or []}
        if a != b:
            reasons.append("風險委員會調整了權重")
    spy = ((market or {}).get("indexes") or {}).get("SPY") or {}
    if abs(spy.get("ret_1d") or 0) >= 0.015:
        reasons.append(f"SPY 單日 {_pct(spy['ret_1d'], True)}")
    vix = (market or {}).get("vix") or {}
    if (vix.get("chg_5d") or 0) >= 3:
        reasons.append(f"VIX 五日上升 {vix['chg_5d']:.1f}")
    if events.get("resolved"):
        reasons.append(f"{len(events['resolved'])} 筆預測到期")
    return {"flag": bool(reasons), "reasons": reasons}


def _series(chart: dict, t: str, n: int = 60) -> list[float]:
    return (chart.get("close", {}).get(t) or [])[-n:]


# def _nav_series(name: str) -> list[dict]:
#     p = ROOT / "fund" / name / "nav.csv"
#     if not p.exists():
#         return []
#     df = pd.read_csv(p)
#     return [{"date": r.date, "nav": float(r.nav), "bench": float(r.bench_nav)} for r in df.itertuples()]


def _nav_series(name: str) -> list[dict]:
    p = ROOT / "fund" / name / "nav.csv"
    if not p.exists():
        return []

    df = pd.read_csv(p)
    rows = []
    for r in df.itertuples():
        try:
            nav = float(r.nav)
            bench = float(r.bench_nav)
        except (TypeError, ValueError):
            continue

        # Remotion props 必須是標準 JSON 數值，不能含 NaN 或 Infinity。
        if not math.isfinite(nav) or not math.isfinite(bench):
            continue

        rows.append({"date": r.date, "nav": nav, "bench": bench})
    return rows


def build(session: str) -> dict:
    d = REPORTS / session
    llm = _read(d / "llm.json")
    if not llm:
        raise FileNotFoundError(f"no llm.json for {session}; no video for a day without research")
    funds = _read(d / "funds.json", [])
    market = _read(d / "market.json")
    chart = _read(d / "chart_data.json", {})
    events = _read(d / "events.json", {})
    picks = _read(d / "picks.json", {}).get("picks", [])
    universe = load_universe().set_index("ticker")
    verdicts, cio = llm["verdicts"], llm.get("cio") or {}
    ai = next((f for f in funds if f["name"] == "ai"), {})
    quant = next((f for f in funds if f["name"] == "quant"), {})
    held = set((ai.get("weights") or {}))
    fired = {w.get("ticker") for w in events.get("fired", [])}

    def name(t):
        return str(universe.at[t, "name"]) if t in universe.index else t

    sig = significance(session, llm, funds, market, events)
    scenes = []

    # 1. open ---------------------------------------------------------------------------------
    nav = lambda f: f.get("perf", {}).get("nav")
    spy_ret = (ai.get("perf") or {}).get("bench_return")
    stance = "全數保留現金" if (ai.get("cash_weight") or 0) >= 0.99 else f"持股 {_pct(1 - (ai.get('cash_weight') or 0), digits=0)}"
    mood = (llm.get("macro") or "").split("市場環境結論：")[-1].split("（")[0].strip() if llm.get("macro") else ""
    scenes.append({
        "id": "open", "type": "open", "chapter": "開場",
        "visual": {"date": session, "mood": mood, "stance": stance,
                   "funds": [{"label": f["label"], "nav": nav(f), "total_return": f["perf"].get("total_return"),
                              "ret_1d": f["perf"].get("ret_1d")} for f in funds],
                   "bench_return": spy_ret, "reasons": sig["reasons"]},
        "lines": [
            {"speaker": "host", "cue": "intro", "text": f"早安，這是{session[5:7].lstrip('0')}月{session[8:].lstrip('0')}日的美股研究日報。"},
            {"speaker": "host", "cue": "funds", "text": f"AI 基金淨值{_money(nav(ai))}元，今天的決定是：{stance}。"
                                         + (f"今天值得看的原因：{'、'.join(sig['reasons'])}。" if sig["reasons"] else "")},
        ]})

    # 2. market -------------------------------------------------------------------------------
    if market:
        idx, br, vix, y10 = market["indexes"], market["breadth"], market.get("vix"), market.get("us10y_pct")
        secs = [{"name": k, "ret_1m": v["median_ret_1m"]} for k, v in market["sectors"].items()]
        macro_line = first_sentence(re.sub(r"^.*?\*\*未來[^*]*\*\*[:：]?", "", llm.get("macro") or "", flags=re.S), 70)
        scenes.append({
            "id": "market", "type": "market", "chapter": "市場環境",
            "visual": {"spy": _series(chart, "SPY"), "qqq": _series(chart, "QQQ"),
                       "spy_5d": idx.get("SPY", {}).get("ret_5d"), "qqq_5d": idx.get("QQQ", {}).get("ret_5d"),
                       "vix": vix, "us10y": y10, "breadth": br, "sectors": secs, "stance": mood},
            "lines": [
                {"speaker": "host", "text": f"先看大盤。SPY 五日{_pct(idx['SPY']['ret_5d'], True)}，QQQ 五日{_pct(idx['QQQ']['ret_5d'], True)}。"},
                {"speaker": "host", "text": f"站上五十日線的個股只有{_pct(br['pct_above_50d'], digits=0)}"
                                             + (f"，VIX 在{vix['last']:.1f}，十年期殖利率{y10['last']:.2f}%。" if vix and y10 else "。")},
                {"speaker": "host", "text": f"總經分析師的結論是：{mood or '中性'}。{macro_line}"},
            ]})

    # 3. quant --------------------------------------------------------------------------------
    top = picks[:10]
    if top:
        scenes.append({
            "id": "quant", "type": "quant", "chapter": "量化初篩",
            "visual": {"picks": [{"ticker": p["ticker"], "name": name(p["ticker"]), "score": p["score"],
                                  "rank": p["rank"]} for p in top]},
            "lines": [{"speaker": "host", "text": "量化初篩前三名是" + "、".join(f"{name(p['ticker'])}" for p in top[:3])
                                                    + f"。這十檔交給分析師團隊逐檔辯論。"}]})

    # 4. focus debates + 5. the rest ----------------------------------------------------------
    focus = pick_focus(verdicts, held, fired)
    for t in focus:
        v, r, panel = verdicts[t]["verdict"], verdicts[t]["risk"], verdicts[t].get("panel") or {}
        deb = parse_debate(d / "debate" / f"{t}.md")
        rounds = [x for x in deb.get("rounds", []) if x["round"] <= 2]
        lines = [{"speaker": "host", "cue": "intro",
                  "text": f"{name(t)}，代號 {t}，現價{_money(chart.get('close', {}).get(t, [None])[-1])}元。"}]
        analysts = []
        for key, cue, label in (("technical", "tech", "技術面"), ("fundamental", "fund", "基本面"), ("news", "news", "新聞面")):
            if deb.get("analysts", {}).get(key):
                analysts.append({"key": cue, "label": label, "stance": deb["analysts"][key]})
                lines.append({"speaker": "host", "cue": cue, "text": f"{label}：{deb['analysts'][key]}"})
        for x in rounds[:2]:   # one bull and one bear statement per video
            lines.append({"speaker": x["side"], "cue": x["side"], "text": first_sentence(x["text"], 70)})
        lines.append({"speaker": "manager", "cue": "verdict",
                      "text": f"研究主管的結論：{RATING_ZH.get(v['rating'], v['rating'])}，信心{v['conviction']}。"
                              + first_sentence(v.get("thesis", ""), 70)})
        so = v.get("second_opinion")
        lines.append({"speaker": "host", "cue": "risk",
                      "text": (f"二審{AGREE_ZH.get(v.get('agreement'), '')}。" if so else "")
                              + (f"風控核准上限{_pct(r['max_weight'], digits=1)}。" if r.get("approved") else "風控不核准建倉。")})
        scenes.append({
            "id": f"debate-{t}", "type": "debate", "chapter": f"{name(t)} 焦點辯論",
            "visual": {"ticker": t, "name": name(t), "series": _series(chart, t, 90), "rating": v["rating"],
                       "analysts": analysts,
                       "conviction": v["conviction"], "target": v.get("target_price"), "stop": v.get("stop_price"),
                       "horizon_days": v.get("horizon_days"), "thesis": v.get("thesis"),
                       "second": {"rating": (so or {}).get("rating"), "agreement": v.get("agreement")} if so else None,
                       "risk": {"approved": r.get("approved"), "max_weight": r.get("max_weight")},
                       "panel": {"score": panel.get("score"),
                                 "members": [{"name": PERSONAS[k], "rating": panel[k]["rating"]} for k in PERSONAS if k in panel]}
                       if panel else None,
                       "bull": first_sentence(next((x["text"] for x in rounds if x["side"] == "bull"), ""), 70),
                       "bear": first_sentence(next((x["text"] for x in rounds if x["side"] == "bear"), ""), 70)},
            "lines": lines})
    rest = [t for t in verdicts if t not in focus]
    if rest:
        scenes.append({
            "id": "others", "type": "others", "chapter": "其餘標的",
            "visual": {"rows": [{"ticker": t, "name": name(t), "rating": verdicts[t]["verdict"]["rating"],
                                 "conviction": verdicts[t]["verdict"]["conviction"],
                                 "approved": verdicts[t]["risk"].get("approved"),
                                 "max_weight": verdicts[t]["risk"].get("max_weight")} for t in rest]},
            "lines": [{"speaker": "host", "text": "其餘" + str(len(rest)) + "檔："
                       + "；".join(f"{name(t)}{RATING_ZH.get(verdicts[t]['verdict']['rating'], '')}" for t in rest[:6]) + "。"}]})

    # 6. committee (only when it ran) -----------------------------------------------------------
    rv = llm.get("portfolio_review") or {}
    if rv.get("diag"):
        diag = rv.get("diag_final") or rv["diag"]
        scenes.append({
            "id": "committee", "type": "committee", "chapter": "風險委員會",
            "visual": {"diag": diag, "draft": (llm.get("cio_draft") or {}).get("target_portfolio"),
                       "final": cio.get("target_portfolio"), "reviews": rv.get("reviews")},
            "lines": [{"speaker": "host", "text": f"組合風險委員會檢查了 CIO 的草案：持股{diag['n_positions']}檔，"
                                                  f"加權 Beta {diag['weighted_beta']}，現金{_pct(diag['cash'], digits=0)}。"}]
                     + [{"speaker": "host", "text": f"{lab}：{first_sentence(rv['reviews'][k], 50)}"}
                        for k, lab in (("aggressive", "積極派"), ("conservative", "保守派"), ("neutral", "中立派"))
                        if (rv.get("reviews") or {}).get(k)]})

    # 7. CIO decision -------------------------------------------------------------------------
    tp = [x for x in cio.get("target_portfolio") or []]
    pending = ai.get("pending") or []
    scenes.append({
        "id": "decision", "type": "decision", "chapter": "CIO 決策",
        "visual": {"target": [{"ticker": x["ticker"], "weight": x.get("weight")} for x in tp],
                   "cash": ai.get("cash_weight"), "pending": pending, "stance": stance,
                   "view": first_sentence(cio.get("market_view", ""), 90)},
        "lines": [{"speaker": "cio", "text": first_sentence(cio.get("commentary", ""), 90)},
                  {"speaker": "cio", "text": (f"明天開盤調整{len(pending)}筆。" if pending else "明天開盤不下單。")}]})

    # 8. memory ---------------------------------------------------------------------------------
    wl, todos = cio.get("watchlist_add") or [], cio.get("todos_add") or []
    if wl or todos:
        scenes.append({
            "id": "memory", "type": "memory", "chapter": "記憶與待辦",
            "visual": {"watchlist": [{"ticker": w["ticker"], "reason": first_sentence(w.get("reason", ""), 40),
                                      "triggers": w.get("triggers"), "expires": w.get("expires")} for w in wl],
                       "todos": [{"due": x["due"], "task": first_sentence(x["task"], 40)} for x in todos]},
            "lines": [{"speaker": "host", "text": f"今天新增{len(wl)}檔觀察名單、{len(todos)}項待辦。"
                       + (f"最近的一項在{todos[0]['due'][5:7].lstrip('0')}月{todos[0]['due'][8:].lstrip('0')}日。" if todos else "")}]})

    # 9. performance ----------------------------------------------------------------------------
    scenes.append({
        "id": "performance", "type": "performance", "chapter": "績效",
        "visual": {"funds": [{"label": f["label"], "perf": f["perf"], "stats": f["stats"]} for f in funds],
                   "nav": {"ai": _nav_series("ai"), "quant": _nav_series("quant")}},
        "lines": [{"speaker": "host", "text": f"績效方面，AI 基金淨值{_money(nav(ai))}元，純量化基金{_money(nav(quant))}元，"
                                               f"相對 SPY 超額{_pct((ai.get('perf') or {}).get('excess_return'), True)}。"}]})

    # 10. outro ---------------------------------------------------------------------------------
    scenes.append({
        "id": "outro", "type": "outro", "chapter": "結尾",
        "visual": {"disclaimer": "本影片由程式自動產生，旁白為 AI 合成語音。僅供研究與紙上交易，不構成投資建議。"},
        "lines": [{"speaker": "host", "text": "以上是今天的日報。這是紙上交易實驗，不構成投資建議，旁白為 AI 合成語音。"}]})

    for s in scenes:
        for ln in s["lines"]:
            ln.setdefault("subtitle", ln["text"])
    facts = sorted(set(re.findall(r"\d+(?:\.\d+)?", json.dumps([s["visual"] for s in scenes] + [s["lines"] for s in scenes],
                                                              ensure_ascii=False))))
    return {"version": VERSION, "date": session, "significant": sig, "facts": facts, "scenes": scenes}


def write(session: str) -> Path:
    sb = build(session)
    out = REPORTS / session / "video"
    out.mkdir(parents=True, exist_ok=True)
    path = out / "storyboard.json"
    path.write_text(json.dumps(sb, ensure_ascii=False, indent=1), encoding="utf-8")
    return path


if __name__ == "__main__":
    import sys
    print(write(sys.argv[1]))
