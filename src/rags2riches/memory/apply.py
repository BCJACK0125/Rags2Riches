"""Apply the LLM stage's memory updates: watchlist, to-dos, lessons."""

import logging
from datetime import date

from rags2riches.memory import store

log = logging.getLogger(__name__)


def apply_updates(out: dict, watch: list[dict], todos: list[dict], session: date, close=None,
                  known: set[str] = frozenset()) -> dict:
    """Mutates watch / todos in place; returns what changed, for the report."""
    changes = {"watch_added": [], "watch_removed": [], "todos_added": [], "todos_done": []}
    cio = out.get("cio") or {}

    # Research managers' "revisit when..." notes on names we are not buying.
    for t, d in out.get("debates", {}).items():
        v = d["verdict"]
        w = v.get("watch") or {}
        if v["rating"] in ("buy", "strong_buy") or not w.get("reason"):
            continue
        triggers = [{"type": k, "value": w[k]} for k in ("price_below", "price_above", "date") if w.get(k)]
        before = len(watch)
        store.add_watch(watch, t, w["reason"], triggers, None, session, source="研究主管",
                        last=None if close is None else close.get(t))
        if len(watch) > before:
            changes["watch_added"].append(watch[-1])

    for w in cio.get("watchlist_add") or []:
        t = str(w.get("ticker", "")).upper()
        if not t:
            continue
        before = len(watch)
        store.add_watch(watch, t, w.get("reason", ""), w.get("triggers") or [], w.get("expires"), session,
                        source="CIO", last=None if close is None else close.get(t))
        if len(watch) > before:
            changes["watch_added"].append(watch[-1])

    remove = set(cio.get("watchlist_remove") or [])
    for w in watch:
        if w.get("id") in remove and w.get("status") in ("active", "triggered"):
            w["status"] = "removed"
            changes["watch_removed"].append(w)
    # Triggered entries are closed once a CIO has seen them (they may be re-added with new triggers).
    if cio:
        for w in watch:
            if w.get("status") == "triggered":
                w["status"] = "handled"

    # A due to-do about a stock stays open until that stock has actually been researched; `deferred` puts it
    # at the front of the next session's queue. Otherwise the CIO closes and re-opens it forever.
    researched = set(out.get("debates") or {})
    waiting: set[str] = set()
    for t in store.due_todos(todos, session):
        names = set(store.task_tickers(t, known))
        if names and not names & researched:
            t.setdefault("deferred", session.isoformat())
            waiting |= names
    for t in todos:
        if t["status"] == "open" and store.never_researchable(t, known):
            t["status"], t["done"] = "done", session.isoformat()
            t["done_note"] = "系統結案：研究流程只涵蓋個股，ETF 不會有研究結論"
            changes["todos_done"].append(t)

    for t in cio.get("todos_add") or []:
        if t.get("task") and t.get("due"):
            names = set(store.task_tickers(t, known))
            if store.never_researchable(t, known) or (names and names <= waiting):
                log.info("to-do not added (ETF research, or already queued): %s", t["task"])
                continue
            item = {"id": store._new_id("t"), "created": session.isoformat(), "due": str(t["due"]),
                    "task": t["task"], "status": "open", "source": "CIO"}
            todos.append(item)
            changes["todos_added"].append(item)
    done = {d.get("id"): d.get("note", "") for d in cio.get("todos_done") or []}
    for t in todos:
        held_open = t.get("deferred") and not researched & set(store.task_tickers(t, known))
        if t["id"] in done and t["status"] == "open" and not held_open:
            t["status"], t["done_note"], t["done"] = "done", done[t["id"]], session.isoformat()
            changes["todos_done"].append(t)

    store.append_lessons(out.get("lessons") or [], session)
    return changes
