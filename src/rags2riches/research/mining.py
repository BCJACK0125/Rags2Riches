"""Weekly factor mining (AlphaCrafter "Miner" / RD-Agent style loop).

1. Re-test the base factors and the current pool on ~4 years of data.
2. Ask the LLM for new candidate factors written in the DSL (research/dsl.py).
3. Backtest each candidate: rank IC against 21-day forward returns, in-sample (first 2/3 of
   the dates) and out-of-sample (last 1/3), plus correlation with existing factors.
4. Accept candidates that are significant in-sample, hold up out-of-sample and add something
   new; drop pool factors that stopped working. The pool lives in config/factor_pool.yaml.
"""

import json
import logging
import math
from datetime import date

import numpy as np
import pandas as pd
import yaml

from rags2riches.data.prices import load_prices
from rags2riches.data.universe import load_universe
from rags2riches.llm.client import LLMClient
from rags2riches.paths import CONFIG, DATA, REPORTS, load_config
from rags2riches.research.dsl import SPEC, FactorError, evaluate, make_data

log = logging.getLogger(__name__)

POOL = CONFIG / "factor_pool.yaml"
LOG = DATA / "factor_mining_log.csv"
HORIZON = 21
STEP = 5

# The hand-written base factors (screen/factors.py) expressed in the DSL, for comparison.
BASE = {
    "mom_12_1": "shift(close, 21) / shift(close, 252) - 1",
    "mom_3m": "ts_pct(close, 63)",
    "rev_1m": "-ts_pct(close, 21)",
    "low_vol": "-ts_std(ret, 60)",
    "trend": "close / ts_mean(close, 200) - 1",
    "volume_surge": "log(ts_mean(volume, 5) / ts_mean(volume, 60))",
}

PROMPT = """你是量化研究員，負責為美股大型股（S&P 500 + Nasdaq-100）挖掘新的 alpha 因子。
目標：預測未來 21 個交易日的「橫斷面相對報酬」（因子值越高，預期相對報酬越高；方向相反也可以，系統會自動翻轉）。

因子必須用以下 DSL 撰寫：
{spec}

現有因子與最近的 rank IC 表現（ic_is：前 2/3 樣本，ic_oos：後 1/3 樣本，t：顯著性）：
{existing}

最近被拒絕的候選（避免重複）：
{rejected}

請提出 {n} 個「與現有因子不同概念」的候選因子，可以參考量價關係、波動結構、反轉與動能的交互、流動性等。
只輸出 JSON：{{"candidates": [{{"name": "snake_case 名稱", "expr": "DSL 表達式", "rationale": "一句話說明經濟直覺"}}]}}"""


def _ic_series(factor: pd.DataFrame, fwd_rank: pd.DataFrame, dates: pd.DatetimeIndex) -> pd.Series:
    f = factor.loc[dates].rank(axis=1, pct=True)
    y = fwd_rank.loc[dates]
    ok = f.notna() & y.notna()
    f, y = f.where(ok), y.where(ok)
    fc = f.sub(f.mean(axis=1), axis=0)
    yc = y.sub(y.mean(axis=1), axis=0)
    ic = (fc * yc).sum(axis=1) / np.sqrt((fc ** 2).sum(axis=1) * (yc ** 2).sum(axis=1))
    return ic[ok.sum(axis=1) >= 50].dropna()


def _t(ic: pd.Series) -> float:
    if len(ic) < 5 or ic.std() == 0:
        return 0.0
    return float(ic.mean() / ic.std() * math.sqrt(len(ic) * STEP / HORIZON))   # overlap-adjusted


def _avg_corr(a: pd.DataFrame, b: pd.DataFrame, dates: pd.DatetimeIndex) -> float:
    ra, rb = a.loc[dates].rank(axis=1, pct=True), b.loc[dates].rank(axis=1, pct=True)
    return float(ra.corrwith(rb, axis=1).mean())


class Lab:
    def __init__(self, prices: dict[str, pd.DataFrame]):
        self.data = make_data(prices)
        close = self.data["close"]
        self.fwd = (close.shift(-HORIZON) / close - 1).rank(axis=1, pct=True)
        idx = close.index
        self.dates = idx[260:len(idx) - HORIZON - 1:STEP]
        cut = int(len(self.dates) * 2 / 3)
        self.is_dates, self.oos_dates = self.dates[:cut], self.dates[cut:]
        self.cache: dict[str, pd.DataFrame] = {}

    def values(self, expr: str) -> pd.DataFrame:
        if expr not in self.cache:
            self.cache[expr] = evaluate(expr, self.data)
        return self.cache[expr]

    def test(self, expr: str) -> dict:
        f = self.values(expr)
        ic_is, ic_oos = _ic_series(f, self.fwd, self.is_dates), _ic_series(f, self.fwd, self.oos_dates)
        full = pd.concat([ic_is, ic_oos])
        recent = full.iloc[-52:]   # about the last year of weekly samples
        return {"ic_is": round(float(ic_is.mean()), 4) if len(ic_is) else 0.0,
                "ic_oos": round(float(ic_oos.mean()), 4) if len(ic_oos) else 0.0,
                "t_is": round(_t(ic_is), 2), "t_full": round(_t(full), 2),
                "ic_recent": round(float(recent.mean()), 4) if len(recent) else 0.0,
                "t_recent": round(_t(recent), 2), "n": int(len(full))}


def load_pool() -> list[dict]:
    if not POOL.exists():
        return []
    return yaml.safe_load(POOL.read_text(encoding="utf-8")) or []


def save_pool(pool: list[dict]) -> None:
    header = ("# 由每週因子挖掘自動維護（python -m rags2riches factor-mine）。\n"
              "# sign：1 表示值越高越好，-1 表示反向使用。可手動刪除不想要的因子。\n")
    POOL.write_text(header + yaml.safe_dump(pool, allow_unicode=True, sort_keys=False), encoding="utf-8")


def pool_scores(prices: dict[str, pd.DataFrame], cfg: dict) -> tuple[pd.DataFrame | None, dict[str, float]]:
    """Today's values of the pool factors (sign applied) and their weights, for the daily screen."""
    pool = load_pool()
    if not pool or not cfg.get("enabled"):
        return None, {}
    data = make_data(prices)
    cols, weights = {}, {}
    each = min(cfg["weight_each"], cfg["max_total"] / len(pool))
    for f in pool:
        try:
            cols[f"pool_{f['name']}"] = evaluate(f["expr"], data).iloc[-1] * f["sign"]
            weights[f"pool_{f['name']}"] = each
        except (FactorError, KeyError) as e:
            log.warning("pool factor %s failed: %s", f.get("name"), e)
    return (pd.DataFrame(cols), weights) if cols else (None, {})


def run_mining(session: date, n_candidates: int = 8) -> str:
    mcfg = load_config("strategy").get("mining", {})
    min_t, min_ic, max_corr = mcfg.get("min_t", 2.0), mcfg.get("min_ic", 0.015), mcfg.get("max_corr", 0.7)
    max_pool, max_new = mcfg.get("max_pool", 8), mcfg.get("max_new_per_week", 2)

    universe = load_universe()
    prices = load_prices(sorted(universe["ticker"]), session, history_days=1500)
    lab = Lab(prices)
    log.info("factor lab: %d tickers, %d sample dates", lab.data["close"].shape[1], len(lab.dates))

    base = {name: lab.test(expr) | {"expr": expr} for name, expr in BASE.items()}
    pool = load_pool()
    kept, dropped = [], []
    for f in pool:
        try:
            stats = lab.test(f["expr"])
        except FactorError as e:
            dropped.append(f | {"why": str(e)})
            continue
        f.update({k: stats[k] for k in ("ic_recent", "t_recent", "t_full")}, last_tested=session.isoformat())
        if f["sign"] * stats["ic_recent"] < 0 or abs(stats["t_full"]) < 1.0:
            dropped.append(f | {"why": f"近一年 IC {stats['ic_recent']:+.4f}、全期 t {stats['t_full']:.2f}，已失效"})
        else:
            kept.append(f)

    existing = {n: {k: s[k] for k in ("ic_is", "ic_oos", "t_full")} | {"expr": s["expr"]} for n, s in base.items()}
    existing |= {f["name"]: {"expr": f["expr"], "sign": f["sign"], "t_full": f["t_full"]} for f in kept}
    rejected = pd.read_csv(LOG).query("accepted == False").tail(30)[["expr", "reason"]].to_dict("records") \
        if LOG.exists() else []

    llm = LLMClient(load_config("llm"), budget_usd=1.0)
    reply = llm.chat_json([{"role": "user", "content": PROMPT.format(
        spec=SPEC, existing=json.dumps(existing, ensure_ascii=False, indent=1),
        rejected=json.dumps(rejected, ensure_ascii=False), n=n_candidates)}], tier="deep", agent="factor_miner")

    reference = {n: lab.values(e) for n, e in BASE.items()} | {f["name"]: lab.values(f["expr"]) for f in kept}
    results = []
    for c in (reply.get("candidates") or [])[:n_candidates]:
        name, expr = str(c.get("name", "f"))[:40], str(c.get("expr", ""))
        row = {"date": session.isoformat(), "name": name, "expr": expr, "rationale": c.get("rationale", "")}
        try:
            stats = lab.test(expr)
        except (FactorError, ValueError, TypeError) as e:
            results.append(row | {"accepted": False, "reason": f"無法計算：{e}"})
            continue
        sign = 1 if stats["ic_is"] >= 0 else -1
        corr = max((abs(_avg_corr(lab.values(expr), v, lab.dates[::4])) for v in reference.values()), default=0.0)
        row |= stats | {"sign": sign, "max_corr": round(corr, 3)}
        if abs(stats["t_is"]) < min_t or abs(stats["ic_is"]) < min_ic:
            row |= {"accepted": False, "reason": f"樣本內不顯著（IC {stats['ic_is']:+.4f}, t {stats['t_is']:.2f}）"}
        elif sign * stats["ic_oos"] < 0.5 * abs(stats["ic_is"]):
            row |= {"accepted": False, "reason": f"樣本外衰退（IC {stats['ic_oos']:+.4f}）"}
        elif corr > max_corr:
            row |= {"accepted": False, "reason": f"與現有因子相關性過高（{corr:.2f}）"}
        else:
            row |= {"accepted": True, "reason": "通過"}
        results.append(row)

    accepted = sorted((r for r in results if r["accepted"]), key=lambda r: -abs(r["t_full"]))[:max_new]
    for r in accepted:
        kept.append({"name": r["name"], "expr": r["expr"], "sign": r["sign"], "rationale": r["rationale"],
                     "added": session.isoformat(), "ic_is": r["ic_is"], "ic_oos": r["ic_oos"],
                     "t_full": r["t_full"], "ic_recent": r["ic_recent"], "t_recent": r["t_recent"]})
    kept = sorted(kept, key=lambda f: -abs(f["t_full"]))[:max_pool]
    save_pool(kept)

    DATA.mkdir(exist_ok=True)
    log_cols = ["date", "name", "expr", "accepted", "reason", "ic_is", "ic_oos", "t_is", "t_full", "max_corr", "rationale"]
    new_log = pd.DataFrame(results).reindex(columns=log_cols)
    (pd.concat([pd.read_csv(LOG), new_log]) if LOG.exists() else new_log).to_csv(LOG, index=False)

    return _write_report(session, base, kept, dropped, results, llm.summary())


def _write_report(session, base, pool, dropped, results, usage) -> str:
    from rags2riches.report import table
    out = REPORTS / "factor_mining"
    out.mkdir(parents=True, exist_ok=True)
    md = [f"# 每週因子挖掘 {session.isoformat()}",
          "樣本：每 5 個交易日取一次，預測 21 日後的橫斷面相對報酬；IC 為 rank IC，t 已調整重疊樣本。",
          "## 基本因子健檢\n\n" + table(["因子", "IC 樣本內", "IC 樣本外", "近一年 IC", "全期 t"], [
              [n, f"{s['ic_is']:+.4f}", f"{s['ic_oos']:+.4f}", f"{s['ic_recent']:+.4f}", f"{s['t_full']:.2f}"]
              for n, s in base.items()]),
          "## 本週候選\n\n" + table(["名稱", "表達式", "結果", "IC 內/外", "t", "最大相關"], [
              [r["name"], f"`{r['expr']}`", "✅ 納入" if r["accepted"] else f"❌ {r['reason']}",
               f"{r.get('ic_is', 0):+.4f} / {r.get('ic_oos', 0):+.4f}" if "ic_is" in r else "—",
               f"{r.get('t_is', 0):.2f}" if "t_is" in r else "—", r.get("max_corr", "—")] for r in results],
              "---|---|---|---:|---:|---:"),
          "## 目前因子池\n\n" + (table(["名稱", "表達式", "方向", "全期 t", "近一年 IC", "加入日"], [
              [f["name"], f"`{f['expr']}`", f["sign"], f.get("t_full"), f.get("ic_recent"), f.get("added")]
              for f in pool], "---|---|---:|---:|---:|---") if pool else "（空）")]
    if dropped:
        md.append("## 本週移除\n\n" + "\n".join(f"- {f['name']}：{f['why']}" for f in dropped))
    md.append(f"LLM 花費 ${usage['spent_usd']:.3f}（{usage['calls']} 次呼叫）。")
    text = "\n\n".join(md) + "\n"
    (out / f"{session.isoformat()}.md").write_text(text, encoding="utf-8")
    return text
