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

VERSION = 3
FOCUS = 2   # stocks that get the full debate; the others are on the board
RATING_ZH = {"buy": "買進", "hold": "持有觀望", "sell": "賣出", "avoid": "避開"}
AGREE_ZH = {"agree": "一致", "partial": "部分分歧", "conflict": "意見相反"}
PERSONAS = {"buffett": "巴菲特", "lynch": "林區", "druckenmiller": "德魯肯米勒", "burry": "貝瑞"}
SECTOR_ZH = {"Information Technology": "資訊科技", "Health Care": "醫療保健", "Financials": "金融",
             "Consumer Discretionary": "非必需消費", "Communication Services": "通訊服務", "Industrials": "工業",
             "Consumer Staples": "必需消費", "Energy": "能源", "Utilities": "公用事業", "Real Estate": "不動產", "Materials": "原物料"}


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


def pick_focus(verdicts: dict, held: set[str], fired: set[str], limit: int = FOCUS) -> list[str]:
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
    return [x for x in chart.get("close", {}).get(t) or [] if _num(x) is not None][-n:]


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


def _finite(x):
    """NaN and infinity become null: the Remotion props must be standard JSON."""
    if isinstance(x, dict):
        return {k: _finite(v) for k, v in x.items()}
    if isinstance(x, list):
        return [_finite(v) for v in x]
    return None if isinstance(x, float) and not math.isfinite(x) else x


def _num(x):
    return x if isinstance(x, (int, float)) and math.isfinite(x) else None


def short_name(name: str) -> str:
    return re.sub(r",? (Inc|Incorporated|Corp|Corporation|Company|Co|Ltd|plc|Group|Holdings)\.?$", "", name).strip()


def plain(text: str) -> str:
    """The agents' shorthand in words a viewer knows."""
    text = re.sub(r"p_outperform\s*[=:]?\s*(?:僅|為)?\s*0?\.(\d\d)", r"跑贏大盤機率\1%", text or "")
    text = text.replace("p_outperform", "跑贏大盤機率").replace("conviction", "信心").replace("watchlist", "觀察名單")
    for k, zh in (("buy", "買進"), ("hold", "觀望"), ("sell", "賣出"), ("avoid", "避開")):
        text = re.sub(rf"(?i)(?<![A-Za-z]){k}\s*評[等級]", zh + "評等", text)
        text = re.sub(rf"(?i)評[等級]\s*(?:轉|為)?\s*{k}(?![A-Za-z])", zh + "評等", text)
    text = re.sub(r"SMA\s*(\d+)", r"\1日均線", text).replace("FCF", "自由現金流")
    text = re.sub(r"(?i)二審\s*agree", "二審一致", text)
    return re.sub(r"(?i)二審\s*(?:partial|分歧\s*[(（]partial[)）])", "二審分歧", text)


def clause(text: str, limit: int = 30) -> str:
    """A label-sized piece of a sentence: as many whole clauses as fit, never cut inside a number or word."""
    text = re.sub(r"[*`#>]", "", plain(text)).strip()
    text = re.sub(r"[（(][^（）()]*[）)]", "", text)
    out = ""
    for part in re.split(r"(?<=[，、；。：])", text):
        if out and len(out + part) > limit:
            break
        out += part
        if out[-1:] in "。；" or len(out) >= limit:
            break
    out = out.rstrip("，、；。：")
    if len(out) <= limit + 6:
        return out
    cut = re.match(rf".{{0,{limit - 1}}}(?![A-Za-z0-9.%])", out)
    return (cut.group(0) if cut and cut.group(0) else out[:limit]) + "…"


def reason(thesis: str, rating: str, limit: int) -> str:
    """Why this rating: for anything but a buy, the part after 「但／惟」 is the reason, not the praise before it."""
    m = re.search(r"(?:但|惟|然而|卻|不過)[是，]?(.+)", thesis or "", re.S)
    return clause(m.group(1) if m and rating != "buy" else thesis, limit)


def opinion(review: str, limit: int = 40) -> str:
    """The first sentence of a committee review or debate turn that says something (not the self-introduction)."""
    parts = [re.sub(r"^\s*(\d+[.、]|[-•])\s*", "", x).strip() for x in re.split(r"[。！？\n]", re.sub(r"[*#`>]", "", review or ""))]
    parts = [re.sub(r"^(身為|作為)[^，]*，\s*", "", x) for x in parts]
    return clause(next((x for x in parts if len(x) >= 12), parts[0] if parts else ""), limit)


def exposure_rules(cio: dict, limit: int = 3) -> list[dict]:
    """「若 A，(則) B」 sentences in the CIO's text that change the exposure: what would change the plan."""
    rules, seen = [], set()
    for text in (cio.get("market_view") or "", cio.get("commentary") or ""):
        for m in re.finditer(r"若([^，；。\n]{4,60})，(?:則|就)?([^；。\n]{4,60})", re.sub(r"[（(][^（）()]*[）)]", "", text)):
            cond, act = plain(m.group(1)).strip(), clause(m.group(2), 24)
            act = re.sub(r"^(降至|降到|提高至|上調至|下調至)", r"曝險\1", act)
            if not re.search(r"曝險|加碼|減碼|降至|降到|上調|提高|下調", act) or not re.search(r"SPY|QQQ|VIX|殖利率|大盤", cond):
                continue
            key = tuple(sorted(set(re.findall(r"SPY|QQQ|VIX|殖利率", cond)))) + (bool(re.search(r"降|減|下調", act)),)
            if key in seen:
                continue
            seen.add(key)
            rules.append({"if": cond, "then": act, "tone": "down" if re.search(r"降|減|下調|防禦", act) else "up"})
    return rules[:limit]


def track_record(session: str) -> dict | None:
    """The research manager's resolved calls up to this session (the panel is a shadow record, not counted)."""
    p = ROOT / "memory" / "predictions.csv"
    if not p.exists():
        return None
    df = pd.read_csv(p)
    df = df[(df["status"] == "resolved") & (df["source"] == "manager") & (df["resolve_date"].astype(str) <= session)]
    hits = df["hit"].astype(str).str.lower().isin(["true", "1", "1.0"])
    return {"n": int(len(df)), "hits": int(hits.sum())} if len(df) else None


def order_reason(text: str) -> str:
    # 「維持4%」 refers to the CIO's own draft; next to a real change of weight it reads as a contradiction
    return re.sub(r"[，、；](?:維持|依)[^，、；]*$", "", clause(re.sub(r"[，；]維持\d[\d.]*%", "", text), 34))


def orders(ai: dict, cio: dict | None = None, draft: dict | None = None) -> list[dict]:
    """Tomorrow's orders. `rule` marks an exit by the fund's own stop/target rule, which overrides the CIO;
    `wanted` is the weight the CIO had set for it, so the video can say why the two differ."""
    want = {x["ticker"]: x.get("weight") or 0.0 for x in (cio or {}).get("target_portfolio") or []}
    first = {x["ticker"]: x.get("reason") or "" for x in (draft or {}).get("target_portfolio") or []}
    out = []
    for x in ai.get("pending") or []:
        t, a, b, why = x["ticker"], x.get("from") or 0.0, x.get("to") or 0.0, x.get("reason") or ""
        if why.startswith("維持原部位") and abs(b - a) >= 0.005:   # unchanged from the draft, but not from today's holding
            why = first.get(t) or why
        o = {"ticker": t, "from": a, "to": b, "reason": order_reason(why), "side": "buy" if b > a else "sell"}
        rule = "目標價" if why.startswith("達到目標價") else "停損價" if why.startswith("停損觸發") else None
        if rule:
            # the level that was hit is the old one; the verdict of today may already carry a new target
            hit = re.search(r"收盤 ([\d.]+) [≤≥] ([\d.]+)", why)
            px, level = (f" {float(x):g}" for x in hit.groups()) if hit else ("", "")
            o.update(rule=rule, wanted=want.get(t, 0.0), reason=f"收盤{px} 觸及先前設定的{rule}{level}，依規則全數賣出" if hit
                     else f"收盤觸及先前設定的{rule}，依規則全數賣出")
        out.append(o)
    return sorted(out, key=lambda x: -abs(x["to"] - x["from"]))


def rule_note(todo: list[dict]) -> str:
    """Why an order differs from what the CIO and the committee just said; '' when nothing was overridden."""
    parts = []
    for rule in ("目標價", "停損價"):
        ts = [x["ticker"] for x in todo if x.get("rule") == rule and x["wanted"] > 0.0005]
        if ts:
            parts.append(f"{'和'.join(ts)}碰到先前設定的{rule}，依規則全數賣出")
    return "；".join(parts) + "，不執行投資長的配置" if parts else ""


def _md(day: str) -> str:
    return f"{int(day[5:7])}月{int(day[8:10])}日"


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
    weights = ai.get("weights") or {}
    held = set(weights)
    fired = {w.get("ticker"): w for w in events.get("fired", [])}
    rank = {p["ticker"]: p["rank"] for p in picks}

    def name(t):
        return short_name(str(universe.at[t, "name"])) if t in universe.index else t

    sig = significance(session, llm, funds, market, events)
    scenes = []
    perf = _finite(ai.get("perf") or {})
    todo = orders(ai, cio, llm.get("cio_draft"))
    note_rule = rule_note(todo)
    target = {x["ticker"]: x.get("weight") or 0.0 for x in cio.get("target_portfolio") or []}
    now = 1 - (ai["cash_weight"] if ai.get("cash_weight") is not None else 1.0)
    # what the portfolio looks like once tomorrow's orders are filled
    after = now + sum(x["to"] - x["from"] for x in todo)
    mood = (llm.get("macro") or "").split("市場環境結論：")[-1].split("（")[0].strip() if llm.get("macro") else ""
    move = "加碼" if after - now > 0.005 else "減碼" if now - after > 0.005 else "按兵不動"
    if move == "按兵不動":
        headline = f"按兵不動，現金留 {_pct(1 - after, digits=0)}"
    else:
        headline = f"{move}到 {_pct(after, digits=0)}，現金留 {_pct(1 - after, digits=0)}"
    focus = pick_focus(verdicts, held, set(fired))

    # 1. open: the one thing to remember, then the numbers behind it ---------------------------
    excess = perf.get("excess_return")
    lead = todo[0] if todo else None
    scenes.append({
        "id": "open", "type": "open", "chapter": "今日重點", "headline": headline,
        "visual": {"date": session, "mood": mood, "from": now, "to": after, "move": move, "n_orders": len(todo),
                   "nav": perf.get("nav"), "ret_1d": perf.get("ret_1d"), "total_return": perf.get("total_return"),
                   "excess": excess, "focus": [{"ticker": t, "name": name(t), "rating": verdicts[t]["verdict"]["rating"]} for t in focus]},
        "lines": [
            {"speaker": "host", "cue": "hook", "text": f"{_md(session)}，AI 投資長的決定是：{headline}。"},
            {"speaker": "host", "cue": "numbers",
             "text": (f"明天開盤有{len(todo)}筆調整，最大的一筆是{lead['ticker']}，從{_pct(lead['from'])}到{_pct(lead['to'])}。"
                      if lead else "明天開盤不下單。")},
            {"speaker": "host", "cue": "agenda", "text": f"等一下看{'和'.join(name(t) for t in focus)}的多空辯論。" if focus else "先看市場。"},
        ]})

    # 2. market -------------------------------------------------------------------------------
    if market:
        idx, br, vix, y10 = market["indexes"], market["breadth"], market.get("vix"), market.get("us10y_pct")
        secs = sorted(({"name": k, "ret_1m": v["median_ret_1m"]} for k, v in market["sectors"].items()
                       if k != "Unknown" and v.get("median_ret_1m") is not None), key=lambda s: -s["ret_1m"])
        spy, qqq = idx.get("SPY") or {}, idx.get("QQQ") or {}
        lines = [{"speaker": "host", "cue": "index",
                  "text": f"先看市場。SPY 近五日{_pct(spy.get('ret_5d'), True)}，QQQ 近五日{_pct(qqq.get('ret_5d'), True)}。"}]
        if vix and y10:
            lines.append({"speaker": "host", "cue": "risk", "text": f"VIX 在{vix['last']:.1f}，十年期殖利率是{y10['last']:.2f}%，"
                                                                    f"站上五十日線的個股有{_pct(br['pct_above_50d'], digits=0)}。"})
        else:
            lines.append({"speaker": "host", "cue": "risk", "text": f"站上五十日線的個股有{_pct(br['pct_above_50d'], digits=0)}。"})
        if secs:
            lines.append({"speaker": "host", "cue": "sectors",
                          "text": "近一個月，" + f"{SECTOR_ZH.get(secs[0]['name'], secs[0]['name'])}最強，"
                                  f"{SECTOR_ZH.get(secs[-1]['name'], secs[-1]['name'])}最弱。"})
        lines.append({"speaker": "host", "cue": "read", "text": f"總經分析師的結論是{mood or '中性'}。"})
        scenes.append({
            "id": "market", "type": "market", "chapter": "市場環境", "headline": f"市場判斷：{mood or '中性'}",
            "visual": {"spy": _series(chart, "SPY"), "qqq": _series(chart, "QQQ"),
                       "indexes": [{"ticker": k, **{f: v.get(f) for f in ("ret_1d", "ret_5d", "ret_1m", "gap_to_sma200")}}
                                   for k, v in (("SPY", spy), ("QQQ", qqq))],
                       "vix": vix, "us10y": y10, "breadth": br,
                       "sectors": [dict(s, zh=SECTOR_ZH.get(s["name"], s["name"])) for s in secs], "stance": mood},
            "lines": lines})

    # 3. focus debates ------------------------------------------------------------------------
    for t in focus:
        v, r = verdicts[t]["verdict"], verdicts[t]["risk"]
        deb = parse_debate(d / "debate" / f"{t}.md")
        rounds = [x for x in deb.get("rounds", []) if x["round"] <= 2]
        price = _num((chart.get("close", {}).get(t) or [None])[-1])
        v = {**v, "target_price": _num(v.get("target_price")), "stop_price": _num(v.get("stop_price"))}
        up = v["target_price"] / price - 1 if price and v.get("target_price") else None
        down = v["stop_price"] / price - 1 if price and v.get("stop_price") else None
        why = ("今天的觀察名單觸發：" + clause(fired[t].get("trigger_note") or "", 24) if t in fired
               else f"目前持有 {_pct(weights[t])}" if t in held
               else f"量化初篩第 {rank[t]} 名" if t in rank else "今天的研究標的")
        analysts = [{"key": key, "label": label, "stance": deb["analysts"][key]}
                    for key, label in (("technical", "技術面"), ("fundamental", "基本面"), ("news", "新聞面"))
                    if deb.get("analysts", {}).get(key)]
        lines = [{"speaker": "host", "cue": "intro", "text": f"{name(t)}，" + (f"現價{_money(price)}元。" if price else "") + f"{why}。"}]
        if analysts:
            lines.append({"speaker": "host", "cue": "case",
                          "text": "，".join(f"{a['label']}{a['stance'].split('（')[0]}" for a in analysts) + "。"})
        for side in ("bull", "bear"):
            x = next((x for x in rounds if x["side"] == side), None)
            points = v.get("key_points" if side == "bull" else "key_risks") or []   # the manager's own summary of each side
            text = points[0] if points else x["text"] if x else ""
            if text:
                lines.append({"speaker": side, "cue": side, "text": opinion(text, 50) + "。"})
        lines.append({"speaker": "manager", "cue": "verdict",
                      "text": f"結論是{RATING_ZH.get(v['rating'], v['rating'])}，信心{v['conviction']}分。{reason(v.get('thesis', ''), v['rating'], 40)}。"})
        so, ord_ = v.get("second_opinion"), next((x for x in todo if x["ticker"] == t), None)
        cat = next((c for c in v.get("catalysts") or [] if str(c.get("date", "")) > session and len(str(c["date"])) == 10), None)
        w0, w1 = weights.get(t, 0.0), ord_["to"] if ord_ else weights.get(t, 0.0)
        ruled = f"投資長原本配置{_pct(ord_['wanted'])}，但{ord_['reason']}" if ord_ and ord_.get("rule") and ord_["wanted"] > 0.0005 else None
        action = (ruled if ruled else f"部位從{_pct(w0)}調到{_pct(w1)}" if ord_ else f"部位維持{_pct(w0)}" if w0 else "這次沒有買進")
        lines.append({"speaker": "host", "cue": "action",
                      "text": (f"風控上限{_pct(r.get('max_weight'))}，{action}。" if r.get("approved") else f"風控沒有核准，{action}。")})
        scenes.append({
            "id": f"debate-{t}", "type": "debate", "chapter": name(t),
            "headline": f"{name(t)}：{RATING_ZH.get(v['rating'], v['rating'])}，信心 {v['conviction']} 分",
            "visual": {"ticker": t, "name": name(t), "why": why, "price": price, "series": _series(chart, t, 90),
                       "rating": v["rating"], "analysts": analysts, "conviction": v["conviction"],
                       "p_outperform": v.get("p_outperform"), "target": v.get("target_price"), "stop": v.get("stop_price"),
                       "upside": up, "downside": down,
                       "reward_risk": round(up / -down, 1) if up and down and up > 0 > down else None,
                       "horizon_days": v.get("horizon_days"), "thesis": clause(v.get("thesis", ""), 60),
                       "second": {"rating": so.get("rating"), "agreement": v.get("agreement")} if so else None,
                       "risk": {"approved": r.get("approved"), "max_weight": r.get("max_weight")},
                       "weight": {"from": w0, "to": w1}, "rule_note": ruled,
                       "catalyst": {"date": cat["date"], "event": clause(cat.get("event", ""), 24)} if cat else None},
            "lines": lines})

    # 4. the board: every other stock with its reason ------------------------------------------
    rest = sorted((t for t in verdicts if t not in focus),
                  key=lambda t: (t not in held, -(verdicts[t]["verdict"].get("conviction") or 0), rank.get(t, 99)))
    if rest:
        count = {}
        for t in rest:
            count[verdicts[t]["verdict"]["rating"]] = count.get(verdicts[t]["verdict"]["rating"], 0) + 1
        short = {"hold": "觀望"}
        tally = ("全部" + short.get(next(iter(count)), RATING_ZH.get(next(iter(count)), "")) if len(count) == 1
                 else "、".join(f"{short.get(k, RATING_ZH.get(k, k))} {n} 檔" for k, n in count.items()))
        scenes.append({
            "id": "others", "type": "others", "chapter": "其餘標的", "headline": f"其餘 {len(rest)} 檔：{tally}",
            "visual": {"total": len(rest),
                       "rows": [{"ticker": t, "name": name(t), "rating": verdicts[t]["verdict"]["rating"],
                                 "conviction": verdicts[t]["verdict"]["conviction"], "held": weights.get(t, 0.0),
                                 "fired": t in fired, "trigger": (fired.get(t) or {}).get("trigger_note"),
                                 "reason": reason(verdicts[t]["verdict"].get("thesis", ""), verdicts[t]["verdict"]["rating"], 26)} for t in rest[:12]]},
            "lines": [{"speaker": "host", "cue": "board", "text": f"其餘{len(rest)}檔的結論：{tally}。"}]
                     + ([{"speaker": "host", "cue": "fired", "text": "其中" + "、".join(name(t) for t in rest if t in fired)
                          + "觸發了觀察條件，已經重新研究。"}] if any(t in fired for t in rest[:12]) else [])})

    # 5. committee (only when it ran) -----------------------------------------------------------
    rv = llm.get("portfolio_review") or {}
    if rv.get("diag"):
        diag = rv["diag"]
        draft = {x["ticker"]: x.get("weight") or 0.0 for x in (llm.get("cio_draft") or {}).get("target_portfolio") or []}
        note = {x["ticker"]: x.get("reason", "") for x in cio.get("target_portfolio") or []}
        changes = sorted(({"ticker": t, "from": draft.get(t, 0.0), "to": target.get(t, 0.0), "reason": order_reason(note.get(t, ""))} for t in set(draft) | set(target)
                          if abs(draft.get(t, 0.0) - target.get(t, 0.0)) >= 0.0005), key=lambda x: -abs(x["to"] - x["from"]))
        voices = [(k, lab) for k, lab in (("aggressive", "積極派"), ("conservative", "保守派"), ("neutral", "中立派"))
                  if (rv.get("reviews") or {}).get(k)]
        big = changes[0] if changes else None
        scenes.append({
            "id": "committee", "type": "committee", "chapter": "風險委員會",
            "headline": f"委員會質疑後，改了 {len(changes)} 處" if changes else "委員會質疑後，維持原案",
            "visual": {"diag": {k: diag.get(k) for k in ("n_positions", "weighted_beta", "cash", "avg_pairwise_corr")},
                       "voices": [{"key": k, "label": lab} for k, lab in voices], "changes": changes, "rule_note": note_rule or None},
            "lines": [{"speaker": "host", "cue": "intro", "text": f"投資長的初稿有{diag['n_positions']}檔、現金{_pct(diag['cash'], digits=0)}，"
                                                                   f"先交給風險委員會挑戰。"}]
                     + [{"speaker": "host", "cue": k, "text": f"{lab}：{opinion(rv['reviews'][k])}。"} for k, lab in voices]
                     + [{"speaker": "host", "cue": "change",
                         "text": f"最後{big['ticker']}從{_pct(big['from'])}改成{_pct(big['to'])}。" if big else "投資長聽完之後，維持原案。"}]
                     + ([{"speaker": "host", "cue": "override", "text": f"不過{note_rule}。"}] if note_rule else [])})

    # 6. CIO decision -------------------------------------------------------------------------
    scenes.append({
        "id": "decision", "type": "decision", "chapter": "投資決策", "headline": headline,
        "visual": {"orders": todo[:6], "n_orders": len(todo), "from": now, "to": after, "rule_note": note_rule or None,
                   "mix": sorted(({"ticker": t, "weight": next((o["to"] for o in todo if o["ticker"] == t), weights.get(t, 0.0))}
                                  for t in held | {o["ticker"] for o in todo}), key=lambda x: -x["weight"])},
        "lines": [{"speaker": "cio", "cue": "orders",
                   "text": (f"明天開盤調整{len(todo)}筆，" + "，".join(f"{x['ticker']}{'加碼' if x['side'] == 'buy' else '減碼'}到{_pct(x['to'])}" if x["to"] else f"{x['ticker']}全數賣出"
                                                                     for x in todo[:2]) + "。") if todo else "明天開盤不下單，維持現有部位。"},
                  *([{"speaker": "cio", "cue": "override", "text": f"{note_rule}。"}] if note_rule else []),
                  {"speaker": "cio", "cue": "mix", "text": f"調整之後，持股大約{_pct(after, digits=0)}，現金{_pct(1 - after, digits=0)}。"}]})

    # 7. what would change the plan -------------------------------------------------------------
    rules = exposure_rules(cio)
    dates = [{"date": x["due"], "text": clause(x["task"], 26), "ticker": None} for x in cio.get("todos_add") or [] if x.get("due")]
    for t, item in verdicts.items():
        for c in item["verdict"].get("catalysts") or []:
            day = str(c.get("date", ""))
            if (t in held or t in focus) and re.fullmatch(r"\d{4}-\d\d-\d\d", day) and day > session:
                dates.append({"date": day, "text": clause(c.get("event", ""), 22), "ticker": t})
    uniq = {(x["date"], x["ticker"]): x for x in sorted(dates, key=lambda x: x["date"])}
    dates = list(uniq.values())[:4]
    if rules or dates:
        lines = [{"speaker": "cio", "cue": "rules", "text": f"如果{x['if']}，{x['then']}。"[:60]} for x in rules[:2]]
        if dates:
            lines.append({"speaker": "host", "cue": "dates", "text": f"下一個要留意的日期是{_md(dates[0]['date'])}，{dates[0]['ticker'] or ''}{dates[0]['text']}。"})
        scenes.append({"id": "watch", "type": "watch", "chapter": "接下來看什麼", "headline": "什麼情況會改變計畫",
                       "visual": {"rules": rules, "dates": dates}, "lines": lines})

    # 8. performance and track record -----------------------------------------------------------
    record = track_record(session)
    today = [x for x in events.get("resolved") or [] if x.get("source") == "manager"]
    ahead = (excess or 0) >= 0
    lines = [{"speaker": "host", "cue": "nav", "text": f"成立{perf.get('days', 0)}個交易日，AI 基金{_pct(perf.get('total_return'), True)}"
                                                        + (f"，SPY {_pct(perf['bench_return'], True)}。" if perf.get("bench_return") is not None else "。")}]
    if record:
        lines.append({"speaker": "host", "cue": "record", "text": f"研究主管到期的預測有{record['n']}筆，命中{record['hits']}筆，"
                                                                   f"命中率{_pct(record['hits'] / record['n'], digits=0)}。"})
    scenes.append({
        "id": "performance", "type": "performance", "chapter": "成績單",
        "headline": f"AI 基金{'領先' if ahead else '落後'} SPY {_pct(abs(excess))}" if excess is not None else "AI 基金的成績單",
        "visual": {"funds": [{"label": f["label"], "nav": f["perf"].get("nav"), "total_return": f["perf"].get("total_return"),
                              "max_drawdown": f["perf"].get("max_drawdown")} for f in (ai, quant) if f],
                   "bench_return": perf.get("bench_return"), "excess": excess, "days": perf.get("days"),
                   "nav": {k: [x for x in _nav_series(k) if str(x["date"]) <= session] for k in ("ai", "quant")},
                   "record": record, "today": {"n": len(today), "hits": sum(bool(x.get("hit")) for x in today)}},
        "lines": lines})

    # 9. outro ----------------------------------------------------------------------------------
    scenes.append({
        "id": "outro", "type": "outro", "chapter": "結尾", "headline": headline,
        "visual": {"disclaimer": "本影片由程式自動產生，旁白為 AI 合成語音。僅供研究與紙上交易，不構成投資建議。",
                   "next": f"{_md(dates[0]['date'])}　{dates[0]['ticker'] or ''} {dates[0]['text']}" if dates else None},
        "lines": [{"speaker": "host", "cue": "end", "text": "這是紙上交易實驗，不構成投資建議，旁白是 AI 合成語音。"}]})

    for s in scenes:
        for ln in s["lines"]:
            ln.setdefault("subtitle", ln["text"])
    return _finite({"version": VERSION, "date": session, "significant": sig, "headline": headline, "scenes": scenes})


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
