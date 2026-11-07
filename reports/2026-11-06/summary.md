# 美股每日報告 2026-11-06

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
| AI 基金 | $98,162 | +0.1% | -1.8% | +1.8% | -1.9% | — | 1 檔 / 現金 80.5% |
| 純量化基金 | $87,100 | +1.4% | -12.9% | -9.2% | -14.1% | — | 10 檔 / 現金 1.9% |
| SPY（對標） | $96,337 | — | -3.7% | — | — | — | — |

Sharpe 等比率需累積至少 20 個交易日才會顯示。

### 純量化基金：下個交易日開盤調整

| 代號 | 目前權重 | 目標權重 | 理由 |
|---|---:|---:|---|
| RVTY | 0.0% | 10.0% | 量化排名 #3 |
| APA | 0.0% | 10.0% | 量化排名 #5 |
| AMD | 0.0% | 10.0% | 量化排名 #7 |
| CPAY | 0.0% | 10.0% | 量化排名 #8 |
| KDP | 0.0% | 10.0% | 量化排名 #11 |
| MU | 8.6% | 0.0% | 不在目標組合 |
| DELL | 8.6% | 0.0% | 不在目標組合 |
| PSX | 9.8% | 0.0% | 不在目標組合 |
| MRNA | 12.7% | 0.0% | 不在目標組合 |
| MRVL | 8.4% | 0.0% | 不在目標組合 |

## 記憶與待辦

**今日到期待辦**

- 2026-11-03 MPC財報後檢視：若回測支撐且基本面無虞，評估小倉位逢低介入（`t-d26507`）
- 2026-11-05 檢視市場廣度指標是否回升（非0%）及VIX是否回落至15以下，評估是否重新建立個股部位（`t-30c98c`）
- 2026-11-05 檢視10/29-11/3財報季結果（ILMN、INTC、MPC、MRNA、CRL），確認INTC（已出清轉watchlist）與CRL（降至1%觀察）財報後是否符合重新納入/加碼組合之條件，以及其餘避開部位的重新評估條件（`t-7934a8`）
- 2026-11-03 檢視AMD（已降至2%）與MPC財報反應，依停損/停利調整部位（`t-1a0062`）
- 2026-11-03 AMD與MPC財報公布，檢視是否觸及stop/target並決定部位去留（`t-32f289`）
- 2026-11-04 追蹤市場廣度指標（50日/200日均線上股票比例）是否回升，作為重新布局個股的前提條件（`t-038ce8`）
- 2026-11-06 LITE財報與併購傳聞結果確認，依watchlist決定是否建倉（`t-d9964f`）
- 2026-11-03 檢視AMD、MPC、RVTY財報結果，依既有停損/目標與watchlist條件重新評估部位（`t-6f9723`）
- 2026-11-04 檢視CRL財報與PSX技術面：若確認守穩SMA50(263.44)則評估加碼至max_weight 5%；若確認跌破則減碼至2%或出場，不在技術面未明時提前調整（`t-22296e`）
- 2026-11-06 檢視MRNA與LITE財報結果，確認是否觸發watchlist條件（`t-81dd55`）
- 2026-11-03 檢視MPC財報結果，若站穩20日線且獲利未惡化可評估逢低介入，否則維持avoid（`t-5e0103`）
- 2026-11-04 檢視APA、CRL財報反應，確認是否觸發停損或轉機訊號（`t-2b057a`）
- 2026-11-06 檢視MRNA財報(RSV/流感數據)結果，決定是否解除avoid評等（`t-9af86b`）

完整清單：`memory/watchlist.yaml`、`memory/todo.md`。

## 預測檢驗

累積到期 6 筆、進行中 29 筆；命中率 100.0%，平均超額報酬 -11.8%。（命中＝看多且跑贏 SPY，或看空且跑輸 SPY）

**影子實驗**（只評分、不影響交易）：panel：到期 9 筆、命中率 100.0%、平均超額 -14.7%。

今日到期：

| 日期 | 代號 | 評等 | 信心 | 報酬 | SPY | 超額 | 命中 |
|---|---|---|---:|---:|---:|---:|---|
| 2026-10-27 | CRL | 避開 | 2 | -5.9% | -4.5% | -1.5% | ✅ |
| 2026-10-28 | CRL | 避開 | 3 | -9.8% | -4.8% | -5.0% | ✅ |
| 2026-10-30 | AMD | 賣出 | 2 | -11.1% | -2.7% | -8.3% | ✅ |

## 市場概況

| 指數 | 收盤 | 1 日 | 1 月 | 3 月 | 距 200 日均線 |
|---|---:|---:|---:|---:|---:|
| SPY | 735.29 | +0.3% | -5.0% | -4.6% | +1.1% |
| QQQ | 656.10 | +1.4% | -12.2% | -8.9% | -3.5% |

## 量化初篩 Top 30

前 15 檔的產業分布：Health Care 6、Energy 4、Information Technology 3、Financials 1、Consumer Staples 1。

| # | 代號 | 公司 | 產業 | 分數 | 收盤 | 1 日 | 1 月 | 3 月 | 12-1 月 | 年化波動 | RSI |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **MPC** | Marathon Petroleum | Energy | 1.14 | 372.74 | -1.2% | -19.6% | +16.7% | +153.0% | 40% | 30 |
| 2 | **VLO** | Valero Energy | Energy | 1.11 | 346.45 | -1.4% | -21.9% | +10.0% | +166.4% | 42% | 31 |
| 3 | **MRNA** | Moderna | Health Care | 1.02 | 254.19 | +5.3% | +29.0% | +325.0% | +736.2% | 234% | 64 |
| 4 | **PSX** | Phillips 66 | Energy | 0.94 | 245.72 | -0.5% | -12.7% | +14.6% | +113.3% | 34% | 33 |
| 5 | **RVTY** | Revvity | Health Care | 0.85 | 155.11 | +2.8% | +2.0% | +33.8% | +64.7% | 43% | 51 |
| 6 | **CRL** | Charles River Laboratories | Health Care | 0.82 | 337.52 | +7.8% | +13.3% | +21.8% | +77.7% | 48% | 54 |
| 7 | **APA** | APA Corporation | Energy | 0.74 | 44.63 | +2.6% | -1.4% | +9.4% | +114.8% | 42% | 42 |
| 8 | **AMD** | Advanced Micro Devices | Information Technology | 0.71 | 449.04 | +11.0% | -27.7% | -4.4% | +142.1% | 75% | 38 |
| 9 | **CPAY** | Corpay | Financials | 0.68 | 455.16 | +1.8% | +13.2% | +13.5% | +53.6% | 25% | 76 |
| 10 | **MU** | Micron Technology | Information Technology | 0.67 | 690.00 | +5.1% | -33.4% | -19.8% | +336.6% | 69% | 31 |
| 11 | **VTRS** | Viatris | Health Care | 0.65 | 19.91 | +5.0% | +14.2% | +23.2% | +68.0% | 26% | 68 |
| 12 | **HPE** | Hewlett Packard Enterprise | Information Technology | 0.64 | 44.77 | +1.4% | -36.9% | -17.9% | +204.9% | 73% | 31 |
| 13 | **KDP** | Keurig Dr Pepper | Consumer Staples | 0.60 | 36.63 | -0.7% | +17.2% | +25.9% | +20.7% | 30% | 64 |
| 14 | **BDX** | Becton Dickinson | Health Care | 0.59 | 211.88 | -0.8% | +15.9% | +18.6% | +35.1% | 25% | 75 |
| 15 | **WST** | West Pharmaceutical Services | Health Care | 0.57 | 399.81 | +1.9% | +10.1% | +13.5% | +28.5% | 22% | 58 |
| 16 | **ABBV** | AbbVie | Health Care | 0.56 | 291.31 | +1.1% | +7.6% | +18.2% | +28.6% | 22% | 60 |
| 17 | **CNC** | Centene Corporation | Health Care | 0.55 | 69.74 | -6.0% | +8.1% | +4.8% | +75.2% | 41% | 53 |
| 18 | **HUM** | Humana | Health Care | 0.53 | 433.74 | +5.3% | +12.3% | +12.7% | +47.7% | 37% | 61 |
| 19 | **ILMN** | Illumina, Inc. | Health Care | 0.53 | 213.13 | +2.5% | -19.4% | +11.1% | +116.1% | 71% | 35 |
| 20 | **EXPD** | Expeditors International | Industrials | 0.52 | 184.61 | -2.3% | -4.7% | +3.1% | +41.9% | 21% | 36 |
| 21 | **HST** | Host Hotels & Resorts | Real Estate | 0.51 | 24.62 | -0.0% | +9.2% | +9.6% | +50.1% | 22% | 53 |
| 22 | **TXN** | Texas Instruments | Information Technology | 0.50 | 277.36 | -0.3% | -3.3% | -0.6% | +79.2% | 38% | 43 |
| 23 | **COP** | ConocoPhillips | Energy | 0.49 | 136.27 | +0.6% | +1.6% | +11.5% | +57.8% | 32% | 43 |
| 24 | **DELL** | Dell Technologies | Information Technology | 0.48 | 328.53 | +3.7% | -42.7% | -28.2% | +280.4% | 84% | 29 |
| 25 | **AAPL** | Apple Inc. | Information Technology | 0.47 | 342.37 | -0.5% | +0.6% | +11.1% | +26.5% | 22% | 50 |
| 26 | **SWK** | Stanley Black & Decker | Industrials | 0.47 | 114.85 | -0.4% | +28.8% | +12.9% | +33.6% | 37% | 75 |
| 27 | **TRGP** | Targa Resources | Energy | 0.47 | 264.59 | -2.7% | -7.9% | -0.2% | +79.9% | 35% | 35 |
| 28 | **GILD** | Gilead Sciences | Health Care | 0.47 | 166.89 | -0.4% | +13.5% | +26.1% | +23.0% | 28% | 60 |
| 29 | **KO** | Coca-Cola Company (The) | Consumer Staples | 0.45 | 95.67 | -0.1% | +9.0% | +10.8% | +31.5% | 18% | 64 |
| 30 | **MAR** | Marriott International | Consumer Discretionary | 0.44 | 416.47 | -0.2% | +15.3% | +19.8% | +28.6% | 22% | 69 |

分數 = 各因子橫斷面 z-score 的加權和：mom_12_1 30%, mom_3m 20%, rev_1m 10%, low_vol 15%, trend 15%, volume_surge 10%。

## 資料品質

- 股票池：520 檔；取得完整歷史：515 檔；通過流動性篩選：513 檔
- 篩選門檻：股價 ≥ $5，20 日平均成交金額 ≥ $20M
- ML 分數：無法取得（could not download output of imbcjack/rags2riches-ml: Traceback (most recent call last): File "<frozen runpy>", line 189, in _run_module_as_main File "<frozen runpy>", line 148, in _get_module_details）

---
產生時間：2026-11-07 06:20 UTC
