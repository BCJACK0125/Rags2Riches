"""Daily report: summary.md, picks.json and screen.csv under reports/<session>/."""

import json
from datetime import datetime, timezone

import pandas as pd

from rags2riches.paths import report_dir

DISCLAIMER = "> 本報告由自動化程式產生，僅供研究與紙上交易，不構成投資建議。"


def pct(x, signed: bool = True) -> str:
    if x is None or pd.isna(x):
        return "—"
    return f"{x:+.1%}" if signed else f"{x:.1%}"


def num(x, fmt: str = "{:.2f}") -> str:
    return "—" if x is None or pd.isna(x) else fmt.format(x)


def table(header: list[str], rows: list[list], align: str | None = None) -> str:
    align = align or "|".join("---:" if i else "---" for i in range(len(header)))
    lines = ["| " + " | ".join(header) + " |", "|" + align + "|"]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)


# ---------------------------------------------------------------- sections
def market_section(ctx: dict) -> str:
    f = ctx["factors"]
    rows = [[t, f"{f.loc[t].price:,.2f}", pct(f.loc[t].ret_1d), pct(f.loc[t].ret_1m),
             pct(f.loc[t].ret_3m), pct(f.loc[t].sma200_gap)] for t in ctx["benchmarks"] if t in f.index]
    return "## 市場概況\n\n" + table(["指數", "收盤", "1 日", "1 月", "3 月", "距 200 日均線"], rows)


def fund_section(ctx: dict) -> str:
    funds = ctx.get("funds") or []
    if not funds:
        return ""
    rows = []
    for fd in funds:
        p = fd["perf"]
        rows.append([fd["label"], f"${p['nav']:,.0f}", pct(p["ret_1d"]), pct(p["total_return"]),
                     pct(p.get("excess_return")), pct(p["max_drawdown"]), num(p["sharpe"]),
                     f"{len(fd['weights'])} 檔 / 現金 {pct(fd['cash_weight'], False)}"])
    p0 = funds[0]["perf"]
    rows.append(["SPY（對標）", f"${p0['nav'] / (1 + p0['total_return']) * (1 + p0['bench_return']):,.0f}",
                 "—", pct(p0["bench_return"]), "—", "—", "—", "—"])
    out = [f"## 紙上基金績效（成立 {funds[0]['inception']}）\n",
           table(["基金", "淨值", "1 日", "成立以來", "超額報酬", "最大回撤", "Sharpe", "持倉"], rows),
           "\nSharpe 等比率需累積至少 20 個交易日才會顯示。"]
    for fd in funds:
        if fd["fills"]:
            out.append(f"\n### {fd['label']}：今日開盤成交\n")
            out.append(table(["代號", "買賣", "股數", "價格", "金額", "已實現損益", "理由"],
                             [[f["ticker"], f["side"], num(f["shares"], "{:,.0f}"), num(f["price"]),
                               num(f["value"], "${:,.0f}"), num(f["realized_pnl"], "${:,.0f}"), f["reason"]]
                              for f in fd["fills"]], "---|---|---:|---:|---:|---:|---"))
        if fd["pending"]:
            out.append(f"\n### {fd['label']}：下個交易日開盤調整\n")
            out.append(table(["代號", "目前權重", "目標權重", "理由"],
                             [[o["ticker"], pct(o["from"], False), pct(o["to"], False), o["reason"]]
                              for o in fd["pending"]], "---|---:|---:|---"))
    return "\n".join(out)


def screen_section(ctx: dict) -> str:
    cfg, ranked = ctx["strategy"], ctx["ranked"]
    top_n = cfg["top_n"]
    sectors = ranked.head(top_n)["sector"].value_counts()
    sector_line = "、".join(f"{s} {n}" for s, n in sectors.items())
    rows = [[r["rank"], f"**{t}**", r["name"], r["sector"], f"{r.score:.2f}", f"{r.price:,.2f}",
             pct(r.ret_1d), pct(r.ret_1m), pct(r.ret_3m), pct(r.ret_12_1), f"{r.vol_60d:.0%}", f"{r.rsi_14:.0f}"]
            for t, r in ranked.head(cfg["report_top"]).iterrows()]
    weights = ", ".join(f"{k} {v:.0%}" for k, v in ctx.get("factor_weights", cfg["factors"]).items())
    return (f"## 量化初篩 Top {cfg['report_top']}\n\n"
            f"前 {top_n} 檔的產業分布：{sector_line}。\n\n"
            + table(["#", "代號", "公司", "產業", "分數", "收盤", "1 日", "1 月", "3 月", "12-1 月", "年化波動", "RSI"], rows,
                    "---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:")
            + f"\n\n分數 = 各因子橫斷面 z-score 的加權和：{weights}。")


def quality_section(ctx: dict) -> str:
    cfg = ctx["strategy"]
    return (f"## 資料品質\n\n- 股票池：{ctx['n_requested']} 檔；取得完整歷史：{len(ctx['factors'])} 檔；"
            f"通過流動性篩選：{len(ctx['ranked'])} 檔\n"
            f"- 篩選門檻：股價 ≥ ${cfg['min_price']:.0f}，20 日平均成交金額 ≥ ${cfg['min_dollar_volume'] / 1e6:.0f}M")


# ---------------------------------------------------------------- writer
def write_report(ctx: dict, extra_sections: list[str] | None = None) -> str:
    session = ctx["session"]
    out = report_dir(session.isoformat())
    out.mkdir(parents=True, exist_ok=True)
    meta = ctx["universe"].set_index("ticker")[["name", "sector"]]
    ranked = ctx["ranked"].join(meta)
    ranked["sector"] = ranked["sector"].fillna("Unknown")
    ctx["ranked"] = ranked
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    sections = [f"# 美股每日報告 {session.isoformat()}", DISCLAIMER]
    sections += [s for s in (extra_sections or []) if s]
    sections += [fund_section(ctx), market_section(ctx), screen_section(ctx), quality_section(ctx)]
    md = "\n\n".join(s for s in sections if s) + f"\n\n---\n產生時間：{generated}\n"
    (out / "summary.md").write_text(md, encoding="utf-8")

    cols = ["rank", "name", "sector", "score", "price", "ret_1d", "ret_1m", "ret_3m",
            "ret_12_1", "vol_60d", "rsi_14"]
    ranked[cols].round(4).to_csv(out / "screen.csv", index_label="ticker")
    picks = ranked.head(ctx["strategy"]["top_n"])
    (out / "picks.json").write_text(json.dumps({
        "session": session.isoformat(), "generated": generated, "stage": "quant_screen",
        "picks": [{"ticker": t, "rank": int(r["rank"]), "score": round(float(r.score), 4)}
                  for t, r in picks.iterrows()],
    }, indent=2), encoding="utf-8")
    return md
