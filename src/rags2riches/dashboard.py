"""Dashboard: NAV / drawdown charts and the repo README, refreshed every run."""

import logging

import pandas as pd

from rags2riches.paths import REPORTS, ROOT
from rags2riches.report import pct, num, table

log = logging.getLogger(__name__)

DASH = REPORTS / "dashboard"
README = ROOT / "README.md"
COLORS = {"ai": "#2563eb", "quant": "#d97706", "bench": "#6b7280"}


def _charts(funds: list[dict], navs: dict[str, pd.DataFrame]) -> bool:
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        log.warning("matplotlib missing; charts skipped")
        return False
    DASH.mkdir(parents=True, exist_ok=True)
    first = next(iter(navs.values()))
    fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 6), sharex=True, gridspec_kw={"height_ratios": [3, 1.4]})
    for fd in funds:
        nav = navs[fd["name"]]
        x = pd.to_datetime(nav["date"])
        growth = nav["nav"] / nav["nav"].iloc[0] * 100
        ax1.plot(x, growth, color=COLORS.get(fd["name"]), lw=2, label=fd["name"].upper())
        dd = nav["nav"] / nav["nav"].cummax() - 1
        ax2.plot(x, dd * 100, color=COLORS.get(fd["name"]), lw=1.5)
    bx = pd.to_datetime(first["date"])
    ax1.plot(bx, first["bench_nav"] / first["bench_nav"].iloc[0] * 100, color=COLORS["bench"], lw=1.5,
             ls="--", label="SPY")
    bdd = first["bench_nav"] / first["bench_nav"].cummax() - 1
    ax2.plot(bx, bdd * 100, color=COLORS["bench"], lw=1, ls="--")
    ax1.set_ylabel("Growth of 100")
    ax1.legend(frameon=False, loc="upper left")
    ax2.set_ylabel("Drawdown %")
    for ax in (ax1, ax2):
        ax.grid(alpha=0.25)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(DASH / "nav.png", dpi=120)
    plt.close(fig)
    return True


def update(ctx: dict, navs: dict[str, pd.DataFrame]) -> None:
    funds, session = ctx["funds"], ctx["session"].isoformat()
    has_chart = _charts(funds, navs) if len(next(iter(navs.values()))) >= 2 else False
    rows = []
    for fd in funds:
        p = fd["perf"]
        rows.append([fd["label"], f"${p['nav']:,.0f}", pct(p["total_return"]), pct(p.get("excess_return")),
                     pct(p["max_drawdown"]), num(p["sharpe"]), num(p.get("beta")),
                     pct(fd["stats"]["win_rate"], False)])
    p0 = funds[0]["perf"]
    rows.append(["SPY", "—", pct(p0.get("bench_return")), "—", "—", "—", "1.00", "—"])
    holdings = []
    for fd in funds:
        top = sorted(fd["weights"].items(), key=lambda kv: -kv[1])[:10]
        holdings.append(f"**{fd['label']}**：" + ("、".join(f"{t} {w:.0%}" for t, w in top) or "全部現金"))
    md = [
        "# Rags2Riches",
        "每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → CIO 決策 → 紙上基金記錄績效，"
        "並把報告、辯論過程、記憶與待辦寫回這個 repo。詳見 [docs/PLAN.md](docs/PLAN.md)。",
        "> 僅供研究與紙上交易，不構成投資建議。",
        f"## 基金績效（更新至 {session}，成立 {funds[0]['inception']}）",
        table(["基金", "淨值", "成立以來", "超額報酬", "最大回撤", "Sharpe", "Beta", "勝率"], rows),
    ]
    if has_chart:
        md.append("![淨值與回撤](reports/dashboard/nav.png)")
    md += ["## 目前持倉", "\n\n".join(holdings),
           "## 連結",
           f"- [最新每日報告](reports/{session}/summary.md)\n"
           "- [待辦事項](memory/todo.md) · [觀察名單](memory/watchlist.yaml) · [教訓](memory/lessons.md)\n"
           "- [致投資人信](reports/monthly/) · [因子挖掘](reports/factor_mining/) · [交易紀錄](fund/ai/ledger.csv)\n"
           "- [設定與機密](docs/SETUP.md)"]
    README.write_text("\n\n".join(md) + "\n", encoding="utf-8")
