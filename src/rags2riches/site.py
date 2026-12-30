"""Static website: one JSON file per report day plus web/index.html, written to site/.

Standard library only, so the Pages workflow needs no installs:

    PYTHONPATH=src python -m rags2riches.site [--out site]
"""

import argparse
import csv
import json
import math
import re
import shutil
from pathlib import Path

from rags2riches.paths import DATA, REPORTS, ROOT

WEB = ROOT / "web"
_DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_PERSONAS = ("buffett", "lynch", "druckenmiller", "burry")
_ROLE_KEYS = {"技術分析師": "tech", "基本面分析師": "fund", "新聞分析師": "news", "多方": "bull", "空方": "bear"}


def _json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _clean(o):
    """NaN / inf become null: browsers reject the bare NaN that json.dumps writes by default."""
    if isinstance(o, float) and not math.isfinite(o):
        return None
    if isinstance(o, dict):
        return {k: _clean(v) for k, v in o.items()}
    if isinstance(o, list):
        return [_clean(v) for v in o]
    return o


def _write(path: Path, obj) -> None:
    path.write_text(json.dumps(_clean(obj), ensure_ascii=False, separators=(",", ":"), allow_nan=False),
                    encoding="utf-8")


def _num(s: str | None) -> float | None:
    try:
        x = float(s.replace(",", "")) if s not in (None, "", "—") else None
        return x if x is None or math.isfinite(x) else None
    except ValueError:
        return None


def _csv(path: Path) -> list[dict]:
    if not path.exists():
        return []
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def _sections(md: str) -> list[tuple[str, str]]:
    """(heading, body) for every ## / ### heading of a markdown file."""
    out, head, buf = [], None, []
    for line in md.splitlines():
        m = re.match(r"^#{2,3}\s+(.*)$", line)
        if m:
            if head is not None:
                out.append((head, "\n".join(buf).strip()))
            head, buf = m.group(1).strip(), []
        elif head is not None:
            buf.append(line)
    if head is not None:
        out.append((head, "\n".join(buf).strip()))
    return out


def _debate(path: Path) -> tuple[list[dict], float | None]:
    if not path.exists():
        return [], None
    md = path.read_text(encoding="utf-8")
    close = None
    if m := re.search(r"收盤 / 目標 / 停損 \| ([\d.,—]+)", md):
        close = _num(m.group(1))
    turns = []
    for head, body in _sections(md):
        role = next((k for name, k in _ROLE_KEYS.items() if head.endswith(name)), None)
        if role and body:
            rnd = re.search(r"第 (\d+) 輪", head)
            turns.append({"role": role, "title": head, "round": int(rnd.group(1)) if rnd else None, "text": body})
    return turns, close


def _macro(summary: str, market: dict | None) -> dict:
    out: dict = {}
    if m := re.search(r"市場環境結論：(\S+?)（信心 (\d)）", summary):
        out["stance"], out["confidence"] = m.group(1), int(m.group(2))
    if m := re.search(r"VIX ([\d.]+)（5 日 ([+-][\d.]+)）", summary):
        out["vix"], out["vix_5d"] = float(m.group(1)), float(m.group(2))
    if m := re.search(r"10 年期殖利率 ([\d.]+)%（1 月 ([+-][\d.]+)）", summary):
        out["us10y"], out["us10y_1m"] = float(m.group(1)), float(m.group(2))
    if m := re.search(r"站上 50 日線 (\d+)%、站上 200 日線 (\d+)%、接近 52 週高點 (\d+)%", summary):
        out["above50"], out["above200"], out["near_high"] = (int(g) / 100 for g in m.groups())
    if market:
        b = market.get("breadth") or {}
        out |= {"above50": b.get("pct_above_50d"), "above200": b.get("pct_above_200d"),
                "near_high": b.get("pct_within_5pct_of_52w_high"), "deep_drawdown": b.get("pct_20pct_below_52w_high")}
        for key, name in (("vix", "vix"), ("us10y_pct", "us10y")):
            if s := market.get(key):
                out[name] = s.get("last")
                out[f"{name}_{'5d' if name == 'vix' else '1m'}"] = s.get("chg_5d" if name == "vix" else "chg_1m")
        out["indexes"] = {t: {k: v.get(k) for k in ("close", "ret_1d", "ret_5d", "ret_1m")}
                          for t, v in (market.get("indexes") or {}).items()}
        out["sectors"] = [{"name": k, "ret_1m": v.get("median_ret_1m")} for k, v in (market.get("sectors") or {}).items()]
    return out


def _quality(summary: str) -> dict:
    m = re.search(r"股票池：(\d+) 檔；取得完整歷史：(\d+) 檔；通過流動性篩選：(\d+) 檔", summary)
    if not m:
        return {}
    req, full, liquid = (int(g) for g in m.groups())
    return {"requested": req, "full_history": full, "liquid": liquid, "degraded": full < 0.8 * req}


def _headline(cio: dict | None, funds: list[dict]) -> str:
    """What the AI fund will actually trade at the next open, not how many names it lists."""
    if not cio:
        return "CIO 缺席，維持原持倉"
    ai = next((f for f in funds if f.get("name") == "ai"), {})
    moves: dict[str, list[str]] = {"新進": [], "出清": [], "加碼": [], "減碼": []}
    for p in ai.get("pending") or []:
        old, new = p.get("from") or 0.0, p.get("to") or 0.0
        kind = "出清" if new <= 0 else "新進" if old <= 0 else "加碼" if new > old else "減碼"
        moves[kind].append(p["ticker"])
    parts = [f"{k} {'、'.join(v) if len(v) <= 2 else f'{len(v)} 檔'}" for k, v in moves.items() if v]
    if parts:
        return "，".join(parts[:2])
    return "按兵不動" if ai.get("weights") else "全數保留現金"


def _predictions() -> list[dict]:
    """Every scored call, oldest first: the season's report card."""
    rows = [{"date": r["date"], "ticker": r["ticker"], "rating": r["rating"], "up": r["direction"] == "up",
             "conviction": int(_num(r.get("conviction")) or 0), "p": _num(r.get("p_outperform")),
             "resolved": r["resolve_date"], "ret": _num(r["return"]), "bench": _num(r["bench_return"]),
             "excess": _num(r["excess_return"]), "hit": r["hit"].lower() in ("true", "1"),
             "source": r.get("source") or "manager"}
            for r in _csv(ROOT / "memory" / "predictions.csv") if r.get("status") == "resolved"]
    return sorted(rows, key=lambda r: (r["resolved"], r["ticker"]))


def _prices(days: list[str], tickers: set[str]) -> dict:
    """Closes on report days for every name the site shows, from the daily screens."""
    close: dict[str, list] = {t: [None] * len(days) for t in sorted(tickers)}
    for i, day in enumerate(days):
        for r in _csv(REPORTS / day / "screen.csv"):
            if r["ticker"] in close:
                close[r["ticker"]][i] = _num(r.get("price"))
    return {"dates": days, "close": {t: c for t, c in close.items() if any(c)}}


def build_day(day: str, universe: dict[str, dict], outcomes: dict | None = None) -> dict:
    d = REPORTS / day
    summary = (d / "summary.md").read_text(encoding="utf-8") if (d / "summary.md").exists() else ""
    llm = _json(d / "llm.json") or {}
    funds = _json(d / "funds.json") or []
    usage = (_json(d / "usage.json") or {}).get("summary") or llm.get("usage") or {}
    cio = llm.get("cio")

    tickers = []
    for t, v in (llm.get("verdicts") or {}).items():
        verdict, risk, panel = v.get("verdict") or {}, v.get("risk") or {}, v.get("panel") or {}
        turns, close = _debate(d / "debate" / f"{t}.md")
        meta = universe.get(t, {})
        tickers.append({
            "ticker": t, "name": meta.get("name"), "sector": meta.get("sector"), "close": close,
            **{k: verdict.get(k) for k in ("rating", "conviction", "horizon_days", "target_price", "stop_price",
                                           "thesis", "key_points", "key_risks", "catalysts", "agreement",
                                           "second_opinion", "p_outperform", "votes")},
            "outcome": (outcomes or {}).get((day, t)),
            "risk": {k: risk.get(k) for k in ("approved", "max_weight", "notes")},
            "panel": {p: panel[p] for p in _PERSONAS if isinstance(panel.get(p), dict)} | {"score": panel.get("score")},
            "debate": turns,
        })
    order = {"strong_buy": 0, "buy": 1, "hold": 2, "sell": 3, "avoid": 4}
    tickers.sort(key=lambda x: (order.get(x["rating"], 9), -(x["conviction"] or 0)))

    screen = [{"ticker": r["ticker"], "name": r.get("name"), "sector": r.get("sector"), "rank": int(r["rank"]),
               "score": _num(r.get("score")), "price": _num(r.get("price")), "ret_1m": _num(r.get("ret_1m")),
               "ret_3m": _num(r.get("ret_3m"))} for r in _csv(d / "screen.csv")[:10]]
    calls = usage.get("calls")
    tok = [p for p in (usage.get("by_provider") or {}).values()]
    return {
        "date": day,
        "generated": (m.group(1) if (m := re.search(r"產生時間：(.+)", summary)) else None),
        "headline": _headline(cio, funds),
        "quality": _quality(summary),
        "macro": _macro(summary, _json(d / "market.json")) | {"text": llm.get("macro")},
        "cio": {k: cio.get(k) for k in ("market_view", "commentary", "target_portfolio", "watchlist_add", "todos_add")}
               if cio else None,
        "errors": llm.get("errors") or {},
        "funds": [{"name": f.get("name"), "label": f.get("label"), "cash_weight": f.get("cash_weight"),
                   "weights": f.get("weights"), "fills": f.get("fills"), "pending": f.get("pending"),
                   **{k: (f.get("perf") or {}).get(k) for k in ("nav", "ret_1d", "total_return", "excess_return",
                                                                 "bench_return", "max_drawdown", "sharpe", "beta")}}
                  for f in funds],
        "tickers": tickers,
        "screen": screen,
        "usage": {"spent": usage.get("spent_usd"), "budget": usage.get("budget_usd"), "calls": calls,
                  "tokens_in": sum(p.get("input_tokens", 0) for p in tok),
                  "tokens_out": sum(p.get("output_tokens", 0) for p in tok)},
        "predictions": (m.group(1) if (m := re.search(r"(累積到期 .+?)（命中", summary)) else None),
    }


def _nav(name: str) -> list[dict]:
    return [{"date": r["date"], "nav": _num(r["nav"]), "bench": _num(r.get("bench_nav"))}
            for r in _csv(ROOT / "fund" / name / "nav.csv")]


def build(out: Path) -> dict:
    universe = {r["ticker"]: r for r in _csv(DATA / "universe.csv")}
    days = sorted(p.name for p in REPORTS.iterdir() if p.is_dir() and _DAY.match(p.name)
                  and (p / "summary.md").exists())
    data = out / "data"
    if out.exists():
        shutil.rmtree(out)
    data.mkdir(parents=True)
    index, shown = [], set()
    scored = _predictions()
    outcomes = {(p["date"], p["ticker"]): p for p in scored if p["source"] == "manager"}
    for day in days:
        rec = build_day(day, universe, outcomes)
        shown |= {t["ticker"] for t in rec["tickers"]} | {t for f in rec["funds"] for t in f.get("weights") or {}}
        _write(data / f"{day}.json", rec)
        ai = next((f for f in rec["funds"] if f["name"] == "ai"), {})
        index.append({"date": day, "headline": rec["headline"], "stance": rec["macro"].get("stance"),
                      "degraded": rec["quality"].get("degraded", False), "cio": rec["cio"] is not None,
                      "n_tickers": len(rec["tickers"]), "ai_nav": ai.get("nav"), "ai_ret": ai.get("ret_1d")})
    _write(data / "index.json", {"days": index, "nav": {"ai": _nav("ai"), "quant": _nav("quant")}, "scored": scored})
    _write(data / "prices.json", _prices(days, shown))
    (out / "privacy.html").write_text((WEB / "privacy.html").read_text(encoding="utf-8"), encoding="utf-8")
    page = (WEB / "index.html").read_text(encoding="utf-8")
    # web/index.html is a page fragment (the artifact preview adds its own skeleton); Pages needs a full document.
    (out / "index.html").write_text("<!doctype html>\n<html lang=\"zh-Hant\">\n<head>\n<meta charset=\"utf-8\">\n"
                                    "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1, viewport-fit=cover\">\n"
                                    "</head>\n<body>\n" + page + "\n</body>\n</html>\n", encoding="utf-8")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    return {"days": len(days), "out": str(out)}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", default=str(ROOT / "site"))
    print(build(Path(ap.parse_args().out)))


if __name__ == "__main__":
    main()
