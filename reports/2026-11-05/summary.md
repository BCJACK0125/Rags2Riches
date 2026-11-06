# 美股每日報告 2026-11-05

> 本報告由自動化程式產生，僅供研究與紙上交易，不構成投資建議。

## CIO 每日評論

今日 LLM 階段沒有執行（所有 LLM 來源都無法使用），AI 基金維持原持倉。

**原因**

- 沒有可用的 API 來源（kaggle benchmarks auth 失敗：Traceback (most recent call last): File "<frozen runpy>", line 189, in _run_module_as_main File "<frozen runpy>", line 148, in _get_module_details File "<frozen runpy>", line 112, in _get_module_detai）
- kaggle 退路失敗：kaggle push failed: Traceback (most recent call last): File "<frozen runpy>", line 189, in _run_module_as_main File "<frozen runpy>", line 148, in _get_module_details File "<frozen runpy>", line 112, 
- colab 退路未設定

## 紙上基金績效（成立 2026-10-16）

| 基金 | 淨值 | 1 日 | 成立以來 | 超額報酬 | 最大回撤 | Sharpe | 持倉 |
|---|---:|---:|---:|---:|---:|---:|---:|
| AI 基金 | $98,103 | -0.9% | -1.9% | +2.1% | -1.9% | — | 1 檔 / 現金 80.6% |
| 純量化基金 | $85,885 | -8.1% | -14.1% | -10.2% | -14.1% | — | 10 檔 / 現金 1.9% |
| SPY（對標） | $96,037 | — | -4.0% | — | — | — | — |

Sharpe 等比率需累積至少 20 個交易日才會顯示。

### AI 基金：今日開盤成交

| 代號 | 買賣 | 股數 | 價格 | 金額 | 已實現損益 | 理由 |
|---|---|---:|---:|---:|---:|---|
| PSX | SELL | 10 | 261.50 | $2,615 | $-147 | 停損觸發（收盤 259.63 ≤ 267.00） |

## 記憶與待辦

**觀察名單觸發**

- CRWD：收盤 217.20 ≤ 236.80（原因：若股價回測SMA50(240.25)附近獲得有效支撐且RSI降溫至40-50區間並企穩，或財報後營益率明確轉正伴隨估值消化，可重新評估多方佈局）
- ILMN：收盤 208.00 ≤ 219.40（原因：若股價跌破219.4支撐且基本面沒有進一步惡化，可留意超跌反彈機會；或站穩250以上確認止跌訊號）
- VLO：收盤 351.23 ≤ 365.00（原因：若站穩SMA20上方顯示動能反轉，或跌破365出現真正超賣修正後止穩，可重新評估進場）

**今日到期待辦**

- 2026-11-03 MPC財報後檢視：若回測支撐且基本面無虞，評估小倉位逢低介入（`t-d26507`）
- 2026-11-05 檢視市場廣度指標是否回升（非0%）及VIX是否回落至15以下，評估是否重新建立個股部位（`t-30c98c`）
- 2026-11-05 檢視10/29-11/3財報季結果（ILMN、INTC、MPC、MRNA、CRL），確認INTC（已出清轉watchlist）與CRL（降至1%觀察）財報後是否符合重新納入/加碼組合之條件，以及其餘避開部位的重新評估條件（`t-7934a8`）
- 2026-11-03 檢視AMD（已降至2%）與MPC財報反應，依停損/停利調整部位（`t-1a0062`）
- 2026-11-03 AMD與MPC財報公布，檢視是否觸及stop/target並決定部位去留（`t-32f289`）
- 2026-11-04 追蹤市場廣度指標（50日/200日均線上股票比例）是否回升，作為重新布局個股的前提條件（`t-038ce8`）
- 2026-11-03 檢視AMD、MPC、RVTY財報結果，依既有停損/目標與watchlist條件重新評估部位（`t-6f9723`）
- 2026-11-04 檢視CRL財報與PSX技術面：若確認守穩SMA50(263.44)則評估加碼至max_weight 5%；若確認跌破則減碼至2%或出場，不在技術面未明時提前調整（`t-22296e`）
- 2026-11-03 檢視MPC財報結果，若站穩20日線且獲利未惡化可評估逢低介入，否則維持avoid（`t-5e0103`）
- 2026-11-04 檢視APA、CRL財報反應，確認是否觸發停損或轉機訊號（`t-2b057a`）

完整清單：`memory/watchlist.yaml`、`memory/todo.md`。

## 預測檢驗

累積到期 3 筆、進行中 32 筆；命中率 100.0%，平均超額報酬 -18.8%。（命中＝看多且跑贏 SPY，或看空且跑輸 SPY）

**影子實驗**（只評分、不影響交易）：panel：到期 5 筆、命中率 100.0%、平均超額 -20.4%。

今日到期：

| 日期 | 代號 | 評等 | 信心 | 報酬 | SPY | 超額 | 命中 |
|---|---|---|---:|---:|---:|---:|---|
| 2026-10-27 | ILMN | 避開 | 2 | -25.6% | -4.8% | -20.8% | ✅ |

## 市場概況

| 指數 | 收盤 | 1 日 | 1 月 | 3 月 | 距 200 日均線 |
|---|---:|---:|---:|---:|---:|
| SPY | 733.00 | -4.4% | -5.7% | -5.0% | +0.8% |
| QQQ | 647.05 | -6.5% | -14.6% | -10.4% | -4.8% |

## 量化初篩 Top 30

前 15 檔的產業分布：Health Care 7、Energy 4、Information Technology 2、Consumer Staples 1、Financials 1。

| # | 代號 | 公司 | 產業 | 分數 | 收盤 | 1 日 | 1 月 | 3 月 | 12-1 月 | 年化波動 | RSI |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **MRNA** | Moderna | Health Care | 1.09 | 241.46 | -6.5% | +22.9% | +308.1% | +727.3% | 234% | 60 |
| 2 | **MPC** | Marathon Petroleum | Energy | 1.07 | 377.32 | -3.9% | -14.7% | +26.9% | +144.7% | 40% | 31 |
| 3 | **VLO** | Valero Energy | Energy | 1.03 | 351.23 | -3.9% | -17.2% | +17.7% | +156.1% | 43% | 33 |
| 4 | **PSX** | Phillips 66 | Energy | 0.90 | 247.04 | -4.8% | -9.0% | +21.8% | +106.0% | 35% | 34 |
| 5 | **RVTY** | Revvity | Health Care | 0.83 | 150.83 | -5.4% | -1.8% | +31.6% | +67.9% | 43% | 47 |
| 6 | **CRL** | Charles River Laboratories | Health Care | 0.69 | 313.02 | -4.1% | +4.2% | +17.0% | +68.9% | 46% | 45 |
| 7 | **CNC** | Centene Corporation | Health Care | 0.65 | 74.17 | -2.4% | +14.1% | +12.8% | +80.0% | 39% | 63 |
| 8 | **BDX** | Becton Dickinson | Health Care | 0.60 | 213.55 | +2.1% | +18.5% | +21.5% | +31.2% | 25% | 78 |
| 9 | **APA** | APA Corporation | Energy | 0.59 | 43.48 | -2.3% | -0.3% | +16.1% | +103.0% | 42% | 37 |
| 10 | **KDP** | Keurig Dr Pepper | Consumer Staples | 0.59 | 36.89 | +0.3% | +20.8% | +23.8% | +19.1% | 32% | 66 |
| 11 | **CPAY** | Corpay | Financials | 0.58 | 447.00 | +6.8% | +11.1% | +13.8% | +54.1% | 26% | 74 |
| 12 | **ILMN** | Illumina, Inc. | Health Care | 0.57 | 208.00 | -8.2% | -22.3% | +10.7% | +129.1% | 71% | 33 |
| 13 | **AMD** | Advanced Micro Devices | Information Technology | 0.56 | 404.40 | -17.3% | -37.4% | -16.3% | +158.3% | 72% | 31 |
| 14 | **MU** | Micron Technology | Information Technology | 0.56 | 656.39 | -17.5% | -39.7% | -25.2% | +399.5% | 69% | 28 |
| 15 | **ABBV** | AbbVie | Health Care | 0.55 | 288.24 | -2.2% | +6.9% | +17.9% | +28.7% | 22% | 57 |
| 16 | **HPE** | Hewlett Packard Enterprise | Information Technology | 0.55 | 44.16 | -11.8% | -38.7% | -16.8% | +211.5% | 73% | 30 |
| 17 | **WST** | West Pharmaceutical Services | Health Care | 0.55 | 392.48 | -4.0% | +7.1% | +10.8% | +28.1% | 22% | 53 |
| 18 | **VTRS** | Viatris | Health Care | 0.52 | 18.97 | -1.3% | +8.5% | +16.3% | +72.6% | 24% | 59 |
| 19 | **EXPD** | Expeditors International | Industrials | 0.51 | 188.87 | -4.5% | -1.0% | +5.7% | +42.1% | 21% | 40 |
| 20 | **GILD** | Gilead Sciences | Health Care | 0.50 | 167.57 | -4.0% | +14.1% | +26.5% | +22.3% | 28% | 61 |
| 21 | **TXN** | Texas Instruments | Information Technology | 0.49 | 278.15 | -10.7% | -3.3% | -2.3% | +84.4% | 38% | 44 |
| 22 | **SWK** | Stanley Black & Decker | Industrials | 0.48 | 115.27 | -2.6% | +30.5% | +11.9% | +38.2% | 37% | 76 |
| 23 | **TRGP** | Targa Resources | Energy | 0.47 | 271.82 | -4.6% | -3.9% | +6.2% | +86.4% | 35% | 38 |
| 24 | **WAT** | Waters Corporation | Health Care | 0.47 | 453.08 | -3.1% | +3.9% | +11.4% | +18.7% | 27% | 52 |
| 25 | **AAPL** | Apple Inc. | Information Technology | 0.46 | 344.17 | -1.5% | +2.2% | +9.9% | +25.1% | 22% | 53 |
| 26 | **LLY** | Lilly (Eli) | Health Care | 0.46 | 1,364.73 | -3.8% | +14.8% | +15.3% | +31.9% | 31% | 63 |
| 27 | **HST** | Host Hotels & Resorts | Real Estate | 0.44 | 24.63 | -5.7% | +10.7% | +6.7% | +49.6% | 22% | 53 |
| 28 | **GWW** | W. W. Grainger | Industrials | 0.44 | 1,451.39 | -2.6% | +14.9% | +13.8% | +33.3% | 23% | 69 |
| 29 | **COP** | ConocoPhillips | Energy | 0.44 | 135.46 | -1.1% | +4.3% | +15.9% | +52.4% | 32% | 41 |
| 30 | **ZBRA** | Zebra Technologies | Information Technology | 0.43 | 321.64 | -3.2% | -16.7% | -14.6% | +48.3% | 33% | 26 |

分數 = 各因子橫斷面 z-score 的加權和：mom_12_1 30%, mom_3m 20%, rev_1m 10%, low_vol 15%, trend 15%, volume_surge 10%。

## 資料品質

- 股票池：520 檔；取得完整歷史：515 檔；通過流動性篩選：513 檔
- 篩選門檻：股價 ≥ $5，20 日平均成交金額 ≥ $20M
- ML 分數：無法取得（could not download output of imbcjack/rags2riches-ml: Traceback (most recent call last): File "<frozen runpy>", line 189, in _run_module_as_main File "<frozen runpy>", line 148, in _get_module_details）

---
產生時間：2026-11-06 02:42 UTC
