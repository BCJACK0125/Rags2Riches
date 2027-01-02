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


_ML_STATES = {"queued": "訓練還在 Kaggle 排隊", "running": "訓練進行中", "error": "訓練失敗", "cancelled": "訓練被取消"}


def _ml_line(info: dict | None) -> str:
    if not info:
        return ""
    if info.get("error"):
        states = info.get("states", {}).values()
        why = next((text for s, text in _ML_STATES.items() if s in states), "Kaggle 沒有可用的訓練結果")
        return f"\n- ML 分數：本期未使用（{why}）；選股只用基本因子"
    if info.get("stale"):
        status = "已過期，未使用"
    else:
        names = {"ml_lgbm": "LightGBM", "ml_kronos": "Kronos"}
        used = [names.get(u, u) for u in info.get("used", [])]
        status = f"採用 {'、'.join(used)}" if used else "未採用，選股不使用 ML 分數"
        if "ml_lgbm" not in info.get("used", []):
            status += "（LightGBM 驗證 IC 未達門檻）"
        if "ml_kronos" not in info.get("used", []):
            status += "；Kronos 只記錄"
    return (f"\n- ML 分數（Kaggle，資料至 {info.get('as_of')}）：{status}；"
            f"LightGBM 驗證 IC {info.get('lgbm_valid_ic_mean')}，Kronos 上週 IC {info.get('kronos_last_week_ic')}"
            + (f"；獲利品質近 21 日 IC {info['quality_ic_21d']}（只記錄）" if "quality_ic_21d" in info else ""))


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
        sections += [cio_section(ctx), review_section(ctx)]
    sections += [fund_section(ctx), debate_section(ctx), memory_section(ctx), prediction_section(ctx),
                 macro_section(ctx),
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


AGREE_ZH = {"agree": "一致", "partial": "部分分歧", "conflict": "意見相反"}
PERSONA_ZH = {"buffett": "巴菲特", "lynch": "林區", "druckenmiller": "德魯肯米勒", "burry": "貝瑞（逆向）"}
RATING_PANEL_ZH = {"buy": "買進", "hold": "觀望", "avoid": "避開"}


def second_section(v: dict) -> str:
    so = v.get("second_opinion")
    if not so:
        return ""
    extra = ""
    if v.get("original_rating"):
        extra = f"（原評等「{RATING_ZH.get(v['original_rating'], v['original_rating'])}」，因意見相反改為觀望）"
    return ("## 二審（另一個模型家族獨立判斷）\n\n"
            f"一致性：**{AGREE_ZH.get(v.get('agreement'), '—')}**{extra}。二審評等："
            f"{RATING_ZH.get(so.get('rating'), so.get('rating'))}（信心 {so.get('conviction')}），"
            f"目標價 {num(so.get('target_price'))}。\n\n> {so.get('thesis', '')}")


def panel_section(panel: dict | None) -> str:
    if not panel:
        return ""
    rows = [[PERSONA_ZH[n], RATING_PANEL_ZH[panel[n]["rating"]], panel[n]["note"]] for n in PERSONA_ZH]
    return ("## 大師評審團（實驗中：只記錄與評分，不影響交易）\n\n"
            + table(["大師", "看法", "理由"], rows, "---|---|---") + f"\n\n共識分數 {panel['score']:+.2f}（-1 到 +1）")


def _weights(cio: dict | None) -> dict[str, float]:
    out = {}
    for x in (cio or {}).get("target_portfolio") or []:
        try:
            out[str(x["ticker"]).upper()] = float(x.get("weight") or 0)
        except (KeyError, TypeError, ValueError):
            continue
    return out


def _weight_changes(draft: dict, final: dict) -> str:
    a, b = _weights(draft), _weights(final)
    changed = [t for t in a.keys() | b.keys() if abs(b.get(t, 0) - a.get(t, 0)) > 1e-9]
    changed.sort(key=lambda t: -max(a.get(t, 0), b.get(t, 0)))
    rows = [[t, pct(a.get(t, 0), False), pct(b.get(t, 0), False), f"{(b.get(t, 0) - a.get(t, 0)) * 100:+.1f} 點"]
            for t in changed]
    return table(["代號", "初稿", "定稿", "變化"], rows, "---|---:|---:|---:") if rows else "委員會意見沒有改變任何權重。"


def write_review(session: str, review: dict | None, draft: dict | None, final: dict | None) -> None:
    if not review:
        return
    names = (("aggressive", "積極派"), ("conservative", "保守派"), ("neutral", "中立派"))
    parts = [f"# 組合風險委員會 {session}", DISCLAIMER,
             "## 初稿的風險診斷\n\n```json\n" + json.dumps(review["diag"], ensure_ascii=False, indent=1) + "\n```"]
    parts += [f"## {zh}\n\n{review['reviews'][k]}" for k, zh in names if k in review["reviews"]]
    if review.get("diag_final"):
        parts.append("## 定稿的風險診斷\n\n```json\n" + json.dumps(review["diag_final"], ensure_ascii=False, indent=1) + "\n```")
    if draft and final:
        parts.append("## 權重變化（初稿 → 定稿）\n\n" + _weight_changes(draft, final))
    (report_dir(session) / "portfolio_review.md").write_text("\n\n".join(parts) + "\n", encoding="utf-8")


def write_debates(session: str, debates: dict) -> None:
    out = report_dir(session) / "debate"
    out.mkdir(parents=True, exist_ok=True)
    for t, d in debates.items():
        v, r, s = d["verdict"], d["risk"], d["sections"]
        md = [f"# {t} 研究紀錄 {session}", DISCLAIMER,
              "## 結論\n\n" + table(["項目", "內容"], [
                  ["評等", f"{RATING_ZH.get(v['rating'], v['rating'])}（信心 {v['conviction']}/5）"],
                  *([["贏過 SPY 的機率", f"{pct(v['p_outperform'], False)}"
                      + (f"（{len(v['votes'])} 次判斷：{'、'.join(pct(p, False) for p in v['votes'])}）" if v.get("votes") else "")]]
                    if v.get("p_outperform") is not None else []),
                  ["收盤 / 目標 / 停損", f"{num(d['close'])} / {num(v.get('target_price'))} / {num(r.get('stop_price'))}"],
                  ["時間範圍", f"{v['horizon_days']} 個交易日"],
                  ["核心論點", v.get("thesis", "")],
                  ["風控", f"{'核准' if r['approved'] else '不核准'}，上限 {pct(r['max_weight'], False)}；{r.get('notes', '')}"],
              ], "---|---"),
              "### 要點\n\n" + "\n".join(f"- {x}" for x in v.get("key_points") or []),
              "### 風險\n\n" + "\n".join(f"- {x}" for x in v.get("key_risks") or []),
              "### 催化劑\n\n" + ("\n".join(f"- {c.get('date') or '日期未定'}：{c.get('event')}"
                                          for c in v.get("catalysts") or []) or "—"),
              second_section(v), panel_section(d.get("panel")),
              "## 技術分析師\n\n" + s["technical"],
              "## 基本面分析師\n\n" + s["fundamental"],
              "## 新聞分析師\n\n" + s["news"],
              "## 多空辯論\n\n" + s["debate"]]
        (out / f"{t}.md").write_text("\n\n".join(md) + "\n", encoding="utf-8")


def cio_section(ctx: dict) -> str:
    llm = ctx.get("llm")
    if llm is None and ctx.get("llm_skipped"):
        return f"## CIO 每日評論\n\n{ctx.get('llm_skip_reason', '')}基金部位與決策維持第一次執行的結果。"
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
                     AGREE_ZH.get(v.get("agreement"), "—"),
                     f"{d['panel']['score']:+.1f}" if d.get("panel") else "—",
                     (v.get("thesis") or "").replace("|", "／")])
    md = ("## 個股研究結論\n\n點代號可看完整辯論紀錄。\n\n"
          + table(["代號", "評等", "信心", "收盤", "目標", "停損", "天數", "風控上限", "二審", "大師團", "核心論點"], rows,
                  "---|---|---:|---:|---:|---:|---:|---:|---|---:|---"))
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
    shadow = {k: v for k, v in (stats.get("by_source") or {}).items() if k != "manager"}
    if shadow or stats.get("shadow_open"):
        detail = "；".join(f"{k}：到期 {v['n']} 筆、命中率 {pct(v['hit_rate'], False)}、平均超額 {pct(v['avg_excess'])}"
                          for k, v in shadow.items()) or f"{stats.get('shadow_open', 0)} 筆進行中，尚無到期"
        md += "\n\n**影子實驗**（只評分、不影響交易）：" + detail + "。"
    if newly is not None and len(newly) and "source" in newly:
        newly = newly[newly["source"] == "manager"]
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


def review_section(ctx: dict) -> str:
    llm = ctx.get("llm")
    rv = (llm or {}).get("review")
    if not rv:
        return ""
    d2 = rv.get("diag_final") or rv["diag"]
    sec = "、".join(f"{k} {v:.0%}" for k, v in list(d2["sector_weights"].items())[:4])
    md = (f"### 組合風險委員會\n\n定稿組合：{d2['n_positions']} 檔、現金 {d2['cash']:.0%}、加權 Beta {d2['weighted_beta']}、"
          f"估計年化波動 {d2['est_annual_vol']:.0%}、個股前三大 {d2['top3_stock_weight']:.0%}、"
          f"持股平均相關 {num(d2['avg_pairwise_corr'])}、產業：{sec}、換手 {d2['turnover']:.0%}。")
    if rv.get("final") and llm.get("cio_draft"):
        md += "\n\n**委員會後的權重變化**\n\n" + _weight_changes(llm["cio_draft"], rv["final"])
    return md + "\n\n三位委員的完整意見見 [portfolio_review.md](portfolio_review.md)。"


def macro_section(ctx: dict) -> str:
    llm, mk = ctx.get("llm"), ctx.get("market")
    if not llm or not llm.get("macro"):
        return ""
    b = (mk or {}).get("breadth", {})
    facts = []
    if mk and mk.get("vix"):
        facts.append(f"VIX {mk['vix']['last']}（5 日 {mk['vix']['chg_5d']:+.1f}）")
    if mk and mk.get("us10y_pct"):
        facts.append(f"10 年期殖利率 {mk['us10y_pct']['last']:.2f}%（1 月 {mk['us10y_pct']['chg_1m']:+.2f}）")
    if b:
        facts.append(f"站上 50 日線 {b['pct_above_50d']:.0%}、站上 200 日線 {b['pct_above_200d']:.0%}、"
                     f"接近 52 週高點 {b['pct_within_5pct_of_52w_high']:.0%}")
    return "## 市場環境\n\n" + ("；".join(facts) + "\n\n" if facts else "") + llm["macro"]
