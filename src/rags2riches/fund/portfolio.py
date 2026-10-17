"""Paper portfolio: state on disk, next-open execution, mark-to-market, stops.

Files under fund/<name>/:
  state.json      cash, inception, last rebalance, pending orders
  positions.csv   current holdings
  ledger.csv      every fill
  nav.csv         one row per session
  holdings.csv    end-of-day holdings per session (for attribution)
"""

import json
import logging
import math
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from rags2riches.paths import ROOT

log = logging.getLogger(__name__)

FUND = ROOT / "fund"
POS_COLS = ["ticker", "shares", "avg_cost", "entry_date", "stop", "target", "note"]
LEDGER_COLS = ["date", "ticker", "side", "shares", "price", "value", "cost",
               "realized_pnl", "reason", "ref"]
NAV_COLS = ["date", "cash", "positions_value", "nav", "n_positions", "bench_close", "bench_nav"]


def _read_csv(path: Path, cols: list[str]) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame(columns=cols)


@dataclass
class Portfolio:
    name: str
    cash: float
    inception: str | None = None
    last_rebalance: str | None = None
    pending: dict | None = None       # {"decided": date, "targets": {t: {...}}, "ref": str}
    positions: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=POS_COLS))
    ledger: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=LEDGER_COLS))
    nav: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(columns=NAV_COLS))
    holdings: pd.DataFrame = field(default_factory=lambda: pd.DataFrame(
        columns=["date", "ticker", "shares", "close", "value"]))
    fills_today: list = field(default_factory=list)

    # ---------- persistence ----------
    @property
    def dir(self) -> Path:
        return FUND / self.name

    @classmethod
    def load(cls, name: str, initial_cash: float) -> "Portfolio":
        d = FUND / name
        state = json.loads((d / "state.json").read_text(encoding="utf-8")) if (d / "state.json").exists() else {}
        p = cls(name=name, cash=state.get("cash", initial_cash), inception=state.get("inception"),
                last_rebalance=state.get("last_rebalance"), pending=state.get("pending"))
        p.positions = _read_csv(d / "positions.csv", POS_COLS)
        p.ledger = _read_csv(d / "ledger.csv", LEDGER_COLS)
        p.nav = _read_csv(d / "nav.csv", NAV_COLS)
        p.holdings = _read_csv(d / "holdings.csv", ["date", "ticker", "shares", "close", "value"])
        return p

    def save(self) -> None:
        self.dir.mkdir(parents=True, exist_ok=True)
        state = {"cash": round(self.cash, 4), "inception": self.inception,
                 "last_rebalance": self.last_rebalance, "pending": self.pending}
        (self.dir / "state.json").write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        self.positions[POS_COLS].to_csv(self.dir / "positions.csv", index=False)
        self.ledger[LEDGER_COLS].to_csv(self.dir / "ledger.csv", index=False)
        self.nav[NAV_COLS].to_csv(self.dir / "nav.csv", index=False)
        self.holdings.to_csv(self.dir / "holdings.csv", index=False)

    # ---------- queries ----------
    @property
    def last_nav_date(self) -> date | None:
        return date.fromisoformat(self.nav["date"].iloc[-1]) if len(self.nav) else None

    @property
    def last_nav(self) -> float:
        return float(self.nav["nav"].iloc[-1]) if len(self.nav) else self.cash

    def shares(self) -> dict[str, float]:
        return dict(zip(self.positions["ticker"], self.positions["shares"]))

    def weights(self, close: pd.Series) -> dict[str, float]:
        nav = self.cash + sum(s * close.get(t, 0) for t, s in self.shares().items())
        return {t: s * close.get(t, 0) / nav for t, s in self.shares().items()} if nav else {}

    # ---------- trading ----------
    def _fill(self, day: date, ticker: str, delta: float, price: float, cost_bps: float,
              reason: str, ref: str, meta: dict) -> None:
        value = delta * price
        cost = abs(value) * cost_bps / 1e4
        self.cash -= value + cost
        pos = self.positions.set_index("ticker")
        realized = 0.0
        if ticker in pos.index:
            row = pos.loc[ticker].copy()
            new_shares = row.shares + delta
            if delta < 0:
                realized = -delta * (price - row.avg_cost)
            else:
                row.avg_cost = (row.shares * row.avg_cost + value) / new_shares
            row.shares = new_shares
            if new_shares <= 1e-9:
                pos = pos.drop(index=ticker)
            else:
                for k in ("stop", "target", "note"):
                    if meta.get(k) is not None:
                        row[k] = meta[k]
                pos.loc[ticker] = row
        elif delta > 0:
            pos.loc[ticker] = pd.Series({"shares": delta, "avg_cost": price, "entry_date": day.isoformat(),
                                         "stop": meta.get("stop"), "target": meta.get("target"),
                                         "note": meta.get("note")})
        self.positions = pos.reset_index().rename(columns={"index": "ticker"})[POS_COLS]
        fill = {"date": day.isoformat(), "ticker": ticker, "side": "BUY" if delta > 0 else "SELL",
                "shares": round(abs(delta), 6), "price": round(price, 4), "value": round(abs(value), 2),
                "cost": round(cost, 2), "realized_pnl": round(realized, 2), "reason": reason, "ref": ref}
        self.ledger = pd.concat([self.ledger, pd.DataFrame([fill])], ignore_index=True)
        self.fills_today.append(fill)

    def execute_pending(self, day: date, open_px: pd.Series, cost_bps: float, min_trade_pct: float) -> None:
        """Fill the pending target portfolio at `day`'s open: sells first, then buys."""
        if not self.pending:
            return
        targets: dict = self.pending["targets"]
        ref = self.pending.get("ref", "")
        held = self.shares()
        nav_open = self.cash + sum(s * open_px.get(t, math.nan) for t, s in held.items()
                                   if not math.isnan(open_px.get(t, math.nan)))
        orders = []
        for t in set(held) | set(targets):
            px = open_px.get(t, math.nan)
            if math.isnan(px) or px <= 0:
                log.warning("%s: no open price for %s on %s; order skipped", self.name, t, day)
                continue
            spec = targets.get(t, {"weight": 0.0, "reason": "不在目標組合"})
            want = math.floor(spec["weight"] * nav_open / px) if spec["weight"] > 0 else 0
            delta = want - held.get(t, 0)
            forced = spec.get("force", False) or want == 0
            if delta == 0 or (abs(delta * px) < min_trade_pct * nav_open and not forced):
                continue
            orders.append((t, delta, px, spec))
        for t, delta, px, spec in sorted(orders, key=lambda o: o[1]):   # sells (negative) first
            if delta > 0:
                affordable = math.floor(self.cash / (px * (1 + cost_bps / 1e4)))
                delta = min(delta, affordable)
                if delta <= 0:
                    continue
            self._fill(day, t, delta, px, cost_bps, spec.get("reason", ""), ref, spec)
        # Positions kept in the target get their stop/target refreshed.
        pos = self.positions.set_index("ticker")
        for t, spec in targets.items():
            if t in pos.index:
                for k in ("stop", "target"):
                    if spec.get(k) is not None:
                        pos.loc[t, k] = spec[k]
        self.positions = pos.reset_index()[POS_COLS]
        self.pending = None

    def mark(self, day: date, close: pd.Series, bench_close: float, initial_cash: float) -> None:
        held = self.shares()
        values = {t: s * close.get(t, math.nan) for t, s in held.items()}
        missing = [t for t, v in values.items() if math.isnan(v)]
        if missing:  # keep last known value rather than dropping to zero
            last = self.holdings[self.holdings["date"] == self.holdings["date"].max()].set_index("ticker")
            for t in missing:
                values[t] = float(last["value"].get(t, 0.0))
        pos_value = sum(values.values())
        nav = self.cash + pos_value
        if self.inception is None:
            self.inception = day.isoformat()
        first_bench = float(self.nav["bench_close"].iloc[0]) if len(self.nav) else bench_close
        row = {"date": day.isoformat(), "cash": round(self.cash, 2), "positions_value": round(pos_value, 2),
               "nav": round(nav, 2), "n_positions": len(held), "bench_close": round(bench_close, 4),
               "bench_nav": round(initial_cash * bench_close / first_bench, 2)}
        self.nav = pd.concat([self.nav, pd.DataFrame([row])], ignore_index=True)
        snap = pd.DataFrame([{"date": day.isoformat(), "ticker": t, "shares": held[t],
                              "close": close.get(t, math.nan), "value": round(values[t], 2)} for t in held])
        if len(snap):
            self.holdings = pd.concat([self.holdings, snap], ignore_index=True)

    def stop_exits(self, close: pd.Series) -> dict[str, dict]:
        """Positions whose close breached their stop or target: exit next open."""
        exits = {}
        for _, r in self.positions.iterrows():
            px = close.get(r.ticker, math.nan)
            if pd.notna(r.stop) and px <= float(r.stop):
                exits[r.ticker] = {"weight": 0.0, "reason": f"停損觸發（收盤 {px:.2f} ≤ {float(r.stop):.2f}）", "force": True}
            elif pd.notna(r.target) and px >= float(r.target):
                exits[r.ticker] = {"weight": 0.0, "reason": f"達到目標價（收盤 {px:.2f} ≥ {float(r.target):.2f}）", "force": True}
        return exits

    def set_targets(self, decided: date, targets: dict[str, dict], ref: str) -> None:
        self.pending = {"decided": decided.isoformat(), "targets": targets, "ref": ref}

    def add_exits(self, decided: date, exits: dict[str, dict], close: pd.Series) -> None:
        """Exit some names while keeping the rest of the book at its current weights."""
        if not exits:
            return
        if self.pending:
            self.pending["targets"].update(exits)
            return
        current = {t: {"weight": w, "reason": "維持"} for t, w in self.weights(close).items()}
        current.update(exits)
        self.set_targets(decided, current, ref="stop")
