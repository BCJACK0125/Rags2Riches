"""Long-term memory kept in the repo.

memory/watchlist.yaml   names to revisit, with price/date triggers
memory/todo.yaml        dated to-dos (people may edit this file too); todo.md is a rendered view
memory/lessons.md       lessons from scored predictions (append-only)
memory/predictions.csv  every rated call, scored when its horizon ends
"""

import math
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
             "bench_return", "excess_return", "hit"]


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
    return pd.read_csv(PREDICTIONS) if PREDICTIONS.exists() else pd.DataFrame(columns=PRED_COLS)


def save_predictions(df: pd.DataFrame) -> None:
    MEMORY.mkdir(exist_ok=True)
    df[PRED_COLS].to_csv(PREDICTIONS, index=False)


def add_predictions(df: pd.DataFrame, debates: dict, session: date) -> pd.DataFrame:
    rows = []
    for t, d in debates.items():
        v = d["verdict"]
        if v["rating"] == "hold":
            continue
        rows.append({"id": _new_id("p"), "date": session.isoformat(), "ticker": t, "rating": v["rating"],
                     "direction": "up" if v["rating"] in ("buy", "strong_buy") else "down",
                     "conviction": v["conviction"], "horizon_days": v["horizon_days"],
                     "entry_price": d["close"], "target_price": v.get("target_price"),
                     "stop_price": d["risk"].get("stop_price"), "thesis": v.get("thesis"), "status": "open"})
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
    done = df[df["status"] == "resolved"].copy()
    if done.empty:
        return {"resolved": 0, "open": int((df["status"] == "open").sum())}
    done["hit"] = done["hit"].astype(str).str.lower().isin(["true", "1"])
    by = lambda col: {str(k): {"n": int(len(g)), "hit_rate": round(float(g["hit"].mean()), 3),  # noqa: E731
                               "avg_excess": round(float(g["excess_return"].astype(float).mean()), 4)}
                      for k, g in done.groupby(col)}
    return {"resolved": int(len(done)), "open": int((df["status"] == "open").sum()),
            "hit_rate": round(float(done["hit"].mean()), 3),
            "avg_excess": round(float(done["excess_return"].astype(float).mean()), 4),
            "by_rating": by("rating"), "by_conviction": by("conviction")}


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
