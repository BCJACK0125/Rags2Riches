"""Daily report: summary.md, picks.json and screen.csv under reports/<session>/."""

import json
from datetime import date, datetime, timezone

import pandas as pd

from rags2riches.paths import report_dir

DISCLAIMER = "> 本報告由自動化程式產生，僅供研究與紙上交易，不構成投資建議。"


def _pct(x: float) -> str:
    return "—" if pd.isna(x) else f"{x:+.1%}"


def _market_table(factors: pd.DataFrame, benchmarks: list[str]) -> str:
    rows = ["| 指數 | 收盤 | 1 日 | 1 月 | 3 月 | 距 200 日均線 |", "|---|---:|---:|---:|---:|---:|"]
    for t in benchmarks:
        if t in factors.index:
            r = factors.loc[t]
            rows.append(f"| {t} | {r.price:,.2f} | {_pct(r.ret_1d)} | {_pct(r.ret_1m)} | "
                        f"{_pct(r.ret_3m)} | {_pct(r.sma200_gap)} |")
    return "\n".join(rows)


def _screen_table(ranked: pd.DataFrame, top: int) -> str:
    rows = ["| # | 代號 | 公司 | 產業 | 分數 | 收盤 | 1 日 | 1 月 | 3 月 | 12-1 月 | 年化波動 | RSI |",
            "|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for t, r in ranked.head(top).iterrows():
        rows.append(f"| {r['rank']} | **{t}** | {r['name']} | {r['sector']} | {r.score:.2f} | "
                    f"{r.price:,.2f} | {_pct(r.ret_1d)} | {_pct(r.ret_1m)} | {_pct(r.ret_3m)} | "
                    f"{_pct(r.ret_12_1)} | {r.vol_60d:.0%} | {r.rsi_14:.0f} |")
    return "\n".join(rows)


def write_report(session: date, ranked: pd.DataFrame, factors: pd.DataFrame,
                 universe: pd.DataFrame, cfg: dict, benchmarks: list[str],
                 n_requested: int) -> str:
    out = report_dir(session.isoformat())
    out.mkdir(parents=True, exist_ok=True)

    meta = universe.set_index("ticker")[["name", "sector"]]
    ranked = ranked.join(meta)
    top_n = cfg["top_n"]
    picks = ranked.head(top_n)

    sectors = picks["sector"].value_counts()
    sector_line = "、".join(f"{s} {n}" for s, n in sectors.items())
    generated = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    md = f"""# 美股每日報告 {session.isoformat()}

{DISCLAIMER}

## 市場概況

{_market_table(factors, benchmarks)}

## 量化初篩 Top {cfg['report_top']}

前 {top_n} 檔進入下一階段（之後會交給多 agent 辯論）。產業分布：{sector_line}。

{_screen_table(ranked, cfg['report_top'])}

分數 = 各因子橫斷面 z-score 的加權和，權重見 `config/strategy.yaml`：
{', '.join(f'{k} {v:.0%}' for k, v in cfg['factors'].items())}。

## 資料品質

- 股票池：{n_requested} 檔；取得完整歷史：{len(factors)} 檔；通過流動性篩選：{len(ranked)} 檔
- 篩選門檻：股價 ≥ ${cfg['min_price']:.0f}，20 日平均成交金額 ≥ ${cfg['min_dollar_volume'] / 1e6:.0f}M

---
產生時間：{generated}
"""
    (out / "summary.md").write_text(md, encoding="utf-8")

    cols = ["rank", "name", "sector", "score", "price", "ret_1d", "ret_1m", "ret_3m",
            "ret_12_1", "vol_60d", "rsi_14"]
    ranked[cols].round(4).to_csv(out / "screen.csv", index_label="ticker")
    (out / "picks.json").write_text(json.dumps({
        "session": session.isoformat(),
        "generated": generated,
        "stage": "quant_screen",
        "picks": [{"ticker": t, "rank": int(r["rank"]), "score": round(float(r.score), 4)}
                  for t, r in picks.iterrows()],
    }, indent=2), encoding="utf-8")
    return md
