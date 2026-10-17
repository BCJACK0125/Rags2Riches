"""Monthly letter to investors: figures computed here, prose written by the LLM."""

from datetime import date

import pandas as pd

from rags2riches.fund.metrics import attribution, performance
from rags2riches.fund.portfolio import Portfolio
from rags2riches.memory import store
from rags2riches.paths import REPORTS
from rags2riches.report import pct, table

MONTHLY = REPORTS / "monthly"


def month_to_report(port: Portfolio, session: date) -> str | None:
    """The just-finished month (YYYY-MM) when `session` is the first session of a new month."""
    dates = port.nav["date"].tolist()
    if len(dates) < 2 or dates[-1] != session.isoformat():
        return None
    prev = dates[-2]
    month = prev[:7]
    if month == session.isoformat()[:7] or (MONTHLY / f"{month}.md").exists():
        return None
    return month


def _period(nav: pd.DataFrame, month: str) -> tuple[str, pd.DataFrame]:
    """(start date = last session before the month or inception, rows of the month incl. start)."""
    before = nav[nav["date"] < month]
    start = before["date"].iloc[-1] if len(before) else nav["date"].iloc[0]
    rows = nav[(nav["date"] >= start) & (nav["date"] <= f"{month}-31")]
    return (start if len(before) else ""), rows


def letter_data(ports: dict[str, Portfolio], month: str, preds: pd.DataFrame) -> dict:
    data = {"month": month, "funds": {}}
    for name, p in ports.items():
        start, rows = _period(p.nav, month)
        nav = rows.set_index("date")
        perf = performance(nav["nav"], nav["bench_nav"])
        trades = p.ledger[(p.ledger["date"] > (start or "")) & (p.ledger["date"] <= f"{month}-31")]
        end = rows["date"].iloc[-1]
        attr = attribution(p.holdings, p.ledger, start, end)
        data["funds"][name] = {
            "return": perf["total_return"], "bench_return": perf.get("bench_return"),
            "max_drawdown": perf["max_drawdown"], "n_trades": int(len(trades)),
            "top_contributors": attr.head(3).to_dict("records"), "top_detractors": attr.tail(3).to_dict("records"),
            "holdings_end": p.holdings[p.holdings["date"] == end][["ticker", "value"]].to_dict("records")}
    month_preds = preds[(preds["status"] == "resolved") & (preds["resolve_date"].astype(str).str[:7] == month)]
    data["predictions"] = store.prediction_stats(month_preds) if len(month_preds) else {"resolved": 0}
    data["lessons"] = [l for l in store.recent_lessons(50) if l.startswith(f"[{month}")]
    return data


def write_letter(month: str, data: dict, prose: str | None, labels: dict[str, str]) -> str:
    MONTHLY.mkdir(parents=True, exist_ok=True)
    rows = []
    for name, f in data["funds"].items():
        rows.append([labels.get(name, name), pct(f["return"]), pct(f["bench_return"]), pct(f["max_drawdown"]),
                     f["n_trades"]])
    contrib = []
    for name, f in data["funds"].items():
        best = "、".join(f"{x['ticker']} (${x['pnl']:,.0f})" for x in f["top_contributors"] if x["pnl"] > 0) or "—"
        worst = "、".join(f"{x['ticker']} (${x['pnl']:,.0f})" for x in f["top_detractors"] if x["pnl"] < 0) or "—"
        contrib.append([labels.get(name, name), best, worst])
    p = data["predictions"]
    md = "\n\n".join([
        f"# 致投資人信 {month}",
        "> 紙上基金，僅供研究，不構成投資建議。",
        "## 本月績效\n\n" + table(["基金", "本月報酬", "SPY", "最大回撤", "交易筆數"], rows),
        "## 主要貢獻與拖累\n\n" + table(["基金", "貢獻", "拖累"], contrib, "---|---|---"),
        f"## 預測檢驗\n\n本月到期 {p.get('resolved', 0)} 筆，命中率 {pct(p.get('hit_rate'), False)}，"
        f"平均超額報酬 {pct(p.get('avg_excess'))}。",
        "## 經理人的話\n\n" + (prose or "（今日 LLM 無法使用，僅列出數據。）"),
    ])
    (MONTHLY / f"{month}.md").write_text(md + "\n", encoding="utf-8")
    return md
