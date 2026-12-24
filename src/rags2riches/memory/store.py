"""Long-term memory kept in the repo.

memory/watchlist.yaml   names to revisit, with price/date triggers
memory/todo.yaml        dated to-dos (people may edit this file too); todo.md is a rendered view
memory/lessons.md       lessons from scored predictions (append-only)
memory/predictions.csv  every rated call, scored when its horizon ends
"""

import math
import re
import uuid
from datetime import date

import pandas as pd
import yaml

from rags2riches.paths import ROOT

MEMORY = ROOT / "memory"
WATCHLIST = MEMORY / "watchlist.yaml"
TODO = MEMORY / "todo.yaml"
TODO_MD = MEMORY / "todo.md"
LESSONS = MEMORY / "lessons.md"
PREDICTIONS = MEMORY / "predictions.csv"

PRED_COLS = ["id", "date", "ticker", "rating", "direction", "conviction", "horizon_days", "entry_price",
             "target_price", "stop_price", "thesis", "status", "resolve_date", "exit_price", "return",
             "bench_return", "excess_return", "hit", "source", "p_outperform"]


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:6]}"


def _load_yaml(path) -> list:
    if not path.exists():
        return []
    return yaml.safe_load(path.read_text(encoding="utf-8")) or []


def _save_yaml(path, items: list, header: str) -> None:
    MEMORY.mkdir(exist_ok=True)
    body = yaml.safe_dump(items, allow_unicode=True, sort_keys=False, default_flow_style=False)
    path.write_text(header + body, encoding="utf-8")


# ------------------------------------------------------------------ watchlist
def load_watchlist() -> list[dict]:
    return _load_yaml(WATCHLIST)


def save_watchlist(items: list[dict]) -> None:
    _save_yaml(WATCHLIST, items, "# 觀察名單：triggers 的 type 可為 price_below / price_above / date。\n"
                                 "# 可以手動新增；id 留空會自動產生。\n")


def check_triggers(items: list[dict], close: pd.Series, session: date) -> list[dict]:
    """Mark triggered / expired entries; return the ones that fired today."""
    fired = []
    today = session.isoformat()
    for w in items:
        w.setdefault("id", _new_id("w"))
        w.setdefault("status", "active")
        if w["status"] != "active":
            continue
        if w.get("expires") and str(w["expires"]) < today:
            w["status"] = "expired"
            continue
        px = close.get(w["ticker"], math.nan)
        hits = []
        for tr in w.get("triggers") or []:
            kind, value = tr.get("type"), tr.get("value")
            try:
                if kind == "price_below" and px <= float(value):
                    hits.append(f"收盤 {px:.2f} ≤ {float(value):.2f}")
                elif kind == "price_above" and px >= float(value):
                    hits.append(f"收盤 {px:.2f} ≥ {float(value):.2f}")
                elif kind == "date" and str(value) <= today:
                    hits.append(f"到達日期 {value}")
            except (TypeError, ValueError):
                continue
        if hits:
            w["status"] = "triggered"
            w["triggered"] = today
            w["trigger_note"] = "；".join(hits)
            fired.append(w)
    return fired


def _plausible(trigger: dict, last: float | None) -> bool:
    """Drop price triggers far from the current price (a model quoting a stale or wrong price)."""
    if trigger.get("type") not in ("price_below", "price_above", "date") or not trigger.get("value"):
        return False
    if trigger["type"] == "date" or last is None or math.isnan(last):
        return True
    try:
        return 0.7 * last <= float(trigger["value"]) <= 1.3 * last
    except (TypeError, ValueError):
        return False


def add_watch(items: list[dict], ticker: str, reason: str, triggers: list[dict], expires: str | None,
              session: date, source: str, last: float | None = None) -> None:
    clean = [t for t in triggers if _plausible(t, last)]
    if not clean:
        return
    for w in items:   # one active entry per ticker: replace it
        if w["ticker"] == ticker and w.get("status") == "active":
            w["status"] = "replaced"
    items.append({"id": _new_id("w"), "ticker": ticker, "added": session.isoformat(), "reason": reason,
                  "triggers": clean, "expires": expires, "status": "active", "source": source})


# ------------------------------------------------------------------ todos
def load_todos() -> list[dict]:
    items = _load_yaml(TODO)
    for t in items:
        t.setdefault("id", _new_id("t"))
        t.setdefault("status", "open")
    return items


def save_todos(items: list[dict]) -> None:
    _save_yaml(TODO, items, "# 待辦事項：可手動新增（due、task 必填），status 為 open / done。\n")
    open_items = sorted((t for t in items if t["status"] == "open"), key=lambda t: str(t.get("due")))
    done = [t for t in items if t["status"] == "done"][-20:]
    lines = ["# 待辦事項", "", "> 由 `todo.yaml` 自動產生；要新增或修改請編輯 `todo.yaml`。", "", "## 未完成", ""]
    lines += [f"- [ ] **{t.get('due')}** {t['task']}（{t.get('source', '')}，`{t['id']}`）" for t in open_items] or ["（無）"]
    lines += ["", "## 最近完成", ""]
    lines += [f"- [x] {t.get('due')} {t['task']} → {t.get('done_note', '')}" for t in reversed(done)] or ["（無）"]
    TODO_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")


def due_todos(items: list[dict], session: date) -> list[dict]:
    return [t for t in items if t["status"] == "open" and str(t.get("due", "")) <= session.isoformat()]


NOT_TICKERS = {"PEG", "CMS", "MA", "IT"}   # real tickers, but in our notes: a ratio, a regulator, an average, a sector
ETFS = {"SPY", "QQQ", "IWM", "DIA", "SMH", "TLT", "GLD", "XLB", "XLC", "XLE", "XLF", "XLI", "XLK", "XLP", "XLRE",
        "XLU", "XLV", "XLY"}


def _symbols(text) -> list[str]:
    """Upper-case words of 2+ letters: a lone "A" or "V" is usually not a ticker."""
    return list(dict.fromkeys(re.findall(r"(?<![A-Za-z0-9.])[A-Z]{2,5}(?![A-Za-z0-9])", str(text or ""))))


def task_tickers(todo: dict, known: set[str]) -> list[str]:
    """Stocks named in a to-do that the research stage can cover."""
    return [t for t in _symbols(todo.get("task")) if t in known and t not in NOT_TICKERS]


def never_researchable(todo: dict, known: set[str]) -> bool:
    """Waits for a formal research verdict on an ETF, which the stock-only research stage never produces."""
    task = str(todo.get("task") or "")
    return (bool(re.search("正式研究|研究結論|研究團隊|風控審查", task)) and not task_tickers(todo, known)
            and any(s in ETFS for s in _symbols(task)))


# ------------------------------------------------------------------ lessons
def recent_lessons(n: int = 15) -> list[str]:
    if not LESSONS.exists():
        return []
    return [l[2:] for l in LESSONS.read_text(encoding="utf-8").splitlines() if l.startswith("- ")][-n:]


def append_lessons(lessons: list[str], session: date) -> None:
    if not lessons:
        return
    MEMORY.mkdir(exist_ok=True)
    if not LESSONS.exists():
        LESSONS.write_text("# 教訓\n\n由到期預測的檢討自動累積。\n\n", encoding="utf-8")
    with open(LESSONS, "a", encoding="utf-8") as f:
        for l in lessons:
            f.write(f"- [{session.isoformat()}] {l.strip()}\n")


# ------------------------------------------------------------------ predictions
def load_predictions() -> pd.DataFrame:
    """source: 'manager' = the live research verdicts; others (e.g. 'panel') are shadow experiments."""
    df = pd.read_csv(PREDICTIONS) if PREDICTIONS.exists() else pd.DataFrame(columns=PRED_COLS)
    if "source" not in df:
        df["source"] = "manager"
    df["source"] = df["source"].fillna("manager")
    if "p_outperform" not in df:
        df["p_outperform"] = math.nan
    return df


def save_predictions(df: pd.DataFrame) -> None:
    MEMORY.mkdir(exist_ok=True)
    df[PRED_COLS].to_csv(PREDICTIONS, index=False)


def add_predictions(df: pd.DataFrame, debates: dict, session: date) -> pd.DataFrame:
    rows = []
    for t, d in debates.items():
        v = d["verdict"]
        if v["rating"] != "hold":
            rows.append({"id": _new_id("p"), "date": session.isoformat(), "ticker": t, "rating": v["rating"],
                         "direction": "up" if v["rating"] in ("buy", "strong_buy") else "down",
                         "conviction": v["conviction"], "horizon_days": v["horizon_days"],
                         "entry_price": d["close"], "target_price": v.get("target_price"),
                         "stop_price": d["risk"].get("stop_price"), "thesis": v.get("thesis"),
                         "status": "open", "source": "manager", "p_outperform": v.get("p_outperform")})
        panel = d.get("panel")   # shadow: scored like any prediction, never used for trading
        if panel and abs(panel["score"]) >= 0.5:
            up = panel["score"] > 0
            rows.append({"id": _new_id("p"), "date": session.isoformat(), "ticker": t,
                         "rating": "buy" if up else "avoid", "direction": "up" if up else "down",
                         "conviction": 3, "horizon_days": v["horizon_days"], "entry_price": d["close"],
                         "thesis": "大師評審團 " + ",".join(f"{n[:3]}:{panel[n]['rating']}" for n in
                                                          ("buffett", "lynch", "druckenmiller", "burry")),
                         "status": "open", "source": "panel"})
    return pd.concat([df, pd.DataFrame(rows, columns=PRED_COLS)], ignore_index=True) if rows else df


def resolve_predictions(df: pd.DataFrame, close: pd.DataFrame, bench: str) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Score open predictions whose horizon has passed. Hit = beat (or lag, for 'down') the benchmark."""
    idx = close.index
    resolved = []
    for i, r in df[df["status"] == "open"].iterrows():
        start = pd.Timestamp(r["date"])
        if start not in idx or r["ticker"] not in close.columns:
            continue
        pos = idx.get_loc(start) + int(r["horizon_days"])
        if pos >= len(idx):
            continue
        end = idx[pos]
        p0, p1 = close.at[start, r["ticker"]], close.at[end, r["ticker"]]
        b0, b1 = close.at[start, bench], close.at[end, bench]
        if any(pd.isna(x) for x in (p0, p1, b0, b1)):
            continue
        ret, bret = p1 / p0 - 1, b1 / b0 - 1
        excess = ret - bret
        df.loc[i, ["status", "resolve_date", "exit_price", "return", "bench_return", "excess_return", "hit"]] = [
            "resolved", end.date().isoformat(), round(p1, 4), round(ret, 4), round(bret, 4), round(excess, 4),
            bool(excess > 0) if r["direction"] == "up" else bool(excess < 0)]
        resolved.append(i)
    return df, df.loc[resolved]


def prediction_stats(df: pd.DataFrame) -> dict:
    """Headline numbers use the live research verdicts only; shadow sources are listed under by_source."""
    done_all = df[df["status"] == "resolved"].copy()
    done_all["hit"] = done_all["hit"].astype(str).str.lower().isin(["true", "1"])
    done_all["excess_return"] = done_all["excess_return"].astype(float)
    live = df[df["source"] == "manager"]
    done = done_all[done_all["source"] == "manager"]
    out = {"resolved": int(len(done)), "open": int((live["status"] == "open").sum())}
    shadow_open = int(((df["source"] != "manager") & (df["status"] == "open")).sum())
    if shadow_open or (done_all["source"] != "manager").any():
        out["shadow_open"] = shadow_open

    def by(frame, col):
        return {str(k): {"n": int(len(g)), "hit_rate": round(float(g["hit"].mean()), 3),
                         "avg_excess": round(float(g["excess_return"].mean()), 4)} for k, g in frame.groupby(col)}

    if len(done):
        out |= {"hit_rate": round(float(done["hit"].mean()), 3), "avg_excess": round(float(done["excess_return"].mean()), 4),
                "by_direction": by(done, "direction"), "by_rating": by(done, "rating"), "by_conviction": by(done, "conviction")}
    p = pd.to_numeric(done["p_outperform"], errors="coerce") if len(done) else pd.Series(dtype=float)
    if p.notna().any():   # Brier score of "beats SPY"; 0.25 is what always saying 50% scores
        won = (done.loc[p.notna(), "excess_return"] > 0).astype(float)
        out["brier"] = {"n": int(p.notna().sum()), "score": round(float(((p.dropna() - won) ** 2).mean()), 4)}
    if len(done_all):
        out["by_source"] = by(done_all, "source")
    return out


def ticker_memory(t: str, preds: pd.DataFrame, watch: list[dict], lessons: list[str]) -> dict:
    p = preds[preds["ticker"] == t].tail(3)
    out = {}
    if len(p):
        out["past_calls"] = p[["date", "rating", "conviction", "entry_price", "thesis", "status",
                               "excess_return"]].to_dict("records")
    w = [x for x in watch if x["ticker"] == t and x.get("status") in ("active", "triggered")]
    if w:
        out["watchlist"] = w
    rel = [l for l in lessons if t in l]
    if rel:
        out["lessons"] = rel
    return out
