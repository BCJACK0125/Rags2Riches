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
            f"- 篩選門檻：股價 ≥ ${cfg['min_price']:.0f}，20 日平均成交金額 ≥ ${cfg['min_dollar_volume'] / 1e6:.0f}M"
            + _ml_line(ctx.get("ml_info")))


def _ml_line(info: dict | None) -> str:
    if not info:
        return ""
    if info.get("error"):
        return f"\n- ML 分數：無法取得（{str(info['error'])[:200]}）"
    status = "已過期，未使用" if info.get("stale") else "已納入"
    return (f"\n- ML 分數（Kaggle GPU，資料至 {info.get('as_of')}）：{status}；"
            f"LightGBM 驗證 IC {info.get('lgbm_valid_ic_mean')}，Kronos 上週 IC {info.get('kronos_last_week_ic')}")


# ---------------------------------------------------------------- writer
def write_report(ctx: dict) -> str:
    session = ctx["session"]
    out = report_dir(session.isoformat())
    out.mkdir(parents=True, exist_ok=True)
    meta = ctx["universe"].set_index("ticker")[["name", "sector"]]
    ranked = ctx["ranked"].join(meta)
    ranked["sector"] = ranked["sector"].fillna("Unknown")
    ctx["ranked"] = ranked
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    sections = [f"# 美股每日報告 {session.isoformat()}", DISCLAIMER]
    if ctx.get("llm_enabled"):
        sections.append(cio_section(ctx))
    sections += [fund_section(ctx), debate_section(ctx), memory_section(ctx), prediction_section(ctx),
                 market_section(ctx), screen_section(ctx), usage_section(ctx), quality_section(ctx)]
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


# ---------------------------------------------------------------- LLM stage
RATING_ZH = {"strong_buy": "強力買進", "buy": "買進", "hold": "持有/觀望", "sell": "賣出", "avoid": "避開"}


def write_debates(session: str, debates: dict) -> None:
    out = report_dir(session) / "debate"
    out.mkdir(parents=True, exist_ok=True)
    for t, d in debates.items():
        v, r, s = d["verdict"], d["risk"], d["sections"]
        md = [f"# {t} 研究紀錄 {session}", DISCLAIMER,
              "## 結論\n\n" + table(["項目", "內容"], [
                  ["評等", f"{RATING_ZH.get(v['rating'], v['rating'])}（信心 {v['conviction']}/5）"],
                  ["收盤 / 目標 / 停損", f"{num(d['close'])} / {num(v.get('target_price'))} / {num(r.get('stop_price'))}"],
                  ["時間範圍", f"{v['horizon_days']} 個交易日"],
                  ["核心論點", v.get("thesis", "")],
                  ["風控", f"{'核准' if r['approved'] else '不核准'}，上限 {pct(r['max_weight'], False)}；{r.get('notes', '')}"],
              ], "---|---"),
              "### 要點\n\n" + "\n".join(f"- {x}" for x in v.get("key_points") or []),
              "### 風險\n\n" + "\n".join(f"- {x}" for x in v.get("key_risks") or []),
              "### 催化劑\n\n" + ("\n".join(f"- {c.get('date') or '日期未定'}：{c.get('event')}"
                                          for c in v.get("catalysts") or []) or "—"),
              "## 技術分析師\n\n" + s["technical"],
              "## 基本面分析師\n\n" + s["fundamental"],
              "## 新聞分析師\n\n" + s["news"],
              "## 多空辯論\n\n" + s["debate"]]
        (out / f"{t}.md").write_text("\n\n".join(md) + "\n", encoding="utf-8")


def cio_section(ctx: dict) -> str:
    llm = ctx.get("llm")
    if llm is None and ctx.get("llm_skipped"):
        return ("## CIO 每日評論\n\n這個交易日先前已經處理過，這次只重建報告，不會再執行 LLM 階段，"
                "以免重複下單與重複花費。基金部位與決策維持第一次執行的結果。")
    if llm is None:
        why = "\n".join(f"- {d}" for d in ctx.get("llm_diagnostics") or [])
        return ("## CIO 每日評論\n\n今日 LLM 階段沒有執行（所有 LLM 來源都無法使用），AI 基金維持原持倉。"
                + (f"\n\n**原因**\n\n{why}" if why else ""))
    cio = llm.get("cio") or {}
    if not cio:
        return "## CIO 每日評論\n\nCIO 今日沒有產出決策（見下方錯誤紀錄），AI 基金維持原持倉。"
    return f"## CIO 每日評論\n\n**市場觀點**：{cio.get('market_view', '')}\n\n{cio.get('commentary', '')}"


def debate_section(ctx: dict) -> str:
    llm = ctx.get("llm")
    if not llm or not llm.get("debates"):
        return ""
    rows = []
    order = sorted(llm["debates"].values(), key=lambda d: (list(RATING_ZH).index(d["verdict"]["rating"]), -d["verdict"]["conviction"]))
    for d in order:
        v, r = d["verdict"], d["risk"]
        rows.append([f"[{d['ticker']}](debate/{d['ticker']}.md)", RATING_ZH.get(v["rating"], v["rating"]),
                     v["conviction"], num(d["close"]), num(v.get("target_price")), num(r.get("stop_price")),
                     v["horizon_days"], pct(r["max_weight"], False) if r["approved"] else "不核准",
                     (v.get("thesis") or "").replace("|", "／")])
    md = ("## 個股研究結論\n\n點代號可看完整辯論紀錄。\n\n"
          + table(["代號", "評等", "信心", "收盤", "目標", "停損", "天數", "風控上限", "核心論點"], rows,
                  "---|---|---:|---:|---:|---:|---:|---:|---"))
    if llm.get("errors"):
        md += "\n\n**未完成**：" + "；".join(f"{k}（{v[:80]}）" for k, v in llm["errors"].items())
    return md


def memory_section(ctx: dict) -> str:
    mem = ctx.get("memory_view") or {}
    parts = []
    if mem.get("fired"):
        parts.append("**觀察名單觸發**\n\n" + "\n".join(
            f"- {w['ticker']}：{w.get('trigger_note')}（原因：{w.get('reason')}）" for w in mem["fired"]))
    if mem.get("due"):
        parts.append("**今日到期待辦**\n\n" + "\n".join(f"- {t.get('due')} {t['task']}（`{t['id']}`）" for t in mem["due"]))
    ch = mem.get("changes") or {}
    if ch.get("todos_done"):
        parts.append("**完成的待辦**\n\n" + "\n".join(f"- {t['task']} → {t.get('done_note', '')}" for t in ch["todos_done"]))
    if ch.get("watch_added"):
        parts.append("**新增觀察**\n\n" + "\n".join(
            f"- {w['ticker']}：{w['reason']}（" + "、".join(f"{x['type']} {x['value']}" for x in w["triggers"])
            + f"；{w.get('source')}）" for w in ch["watch_added"]))
    if ch.get("todos_added"):
        parts.append("**新增待辦**\n\n" + "\n".join(f"- {t['due']} {t['task']}" for t in ch["todos_added"]))
    if not parts:
        return ""
    return "## 記憶與待辦\n\n" + "\n\n".join(parts) + "\n\n完整清單：`memory/watchlist.yaml`、`memory/todo.md`。"


def prediction_section(ctx: dict) -> str:
    mem = ctx.get("memory_view") or {}
    stats, newly = mem.get("pred_stats") or {}, mem.get("resolved")
    if not stats or (not stats.get("resolved") and not stats.get("open")):
        return ""
    md = (f"## 預測檢驗\n\n累積到期 {stats.get('resolved', 0)} 筆、進行中 {stats.get('open', 0)} 筆；"
          f"命中率 {pct(stats.get('hit_rate'), False)}，平均超額報酬 {pct(stats.get('avg_excess'))}。"
          "（命中＝看多且跑贏 SPY，或看空且跑輸 SPY）")
    if newly is not None and len(newly):
        md += "\n\n今日到期：\n\n" + table(["日期", "代號", "評等", "信心", "報酬", "SPY", "超額", "命中"], [
            [r["date"], r["ticker"], RATING_ZH.get(r["rating"], r["rating"]), r["conviction"], pct(r["return"]),
             pct(r["bench_return"]), pct(r["excess_return"]), "✅" if str(r["hit"]).lower() == "true" else "❌"]
            for _, r in newly.iterrows()], "---|---|---|---:|---:|---:|---:|---")
    return md


def usage_section(ctx: dict) -> str:
    llm = ctx.get("llm")
    if not llm:
        return ""
    u = llm["usage"]
    return (f"## LLM 用量\n\n後端：{llm.get('backend')}；呼叫 {u['calls']} 次；花費 ${u['spent_usd']:.2f}"
            f"（每日上限 ${u['budget_usd']:.2f}）。")
