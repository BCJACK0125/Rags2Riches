# 美股每日報告 2026-11-03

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
| AI 基金 | $98,764 | +0.0% | -1.2% | -0.1% | -1.3% | — | 2 檔 / 現金 77.4% |
| 純量化基金 | $97,557 | +2.1% | -2.4% | -1.3% | -4.4% | — | 10 檔 / 現金 1.7% |
| SPY（對標） | $98,834 | — | -1.2% | — | — | — | — |

Sharpe 等比率需累積至少 20 個交易日才會顯示。

## 記憶與待辦

**觀察名單觸發**

- HUBB：收盤 449.27 ≥ 447.00（原因：財報後技術面全面破位但基本面仍佳，追蹤超賣反彈或跌破52週低點402.45確認空頭延續）

**今日到期待辦**

- 2026-11-03 MPC財報後檢視：若回測支撐且基本面無虞，評估小倉位逢低介入（`t-d26507`）
- 2026-11-03 檢視AMD（已降至2%）與MPC財報反應，依停損/停利調整部位（`t-1a0062`）
- 2026-11-03 AMD與MPC財報公布，檢視是否觸及stop/target並決定部位去留（`t-32f289`）
- 2026-11-03 檢視AMD、MPC、RVTY財報結果，依既有停損/目標與watchlist條件重新評估部位（`t-6f9723`）
- 2026-11-03 檢視MPC財報結果，若站穩20日線且獲利未惡化可評估逢低介入，否則維持avoid（`t-5e0103`）

完整清單：`memory/watchlist.yaml`、`memory/todo.md`。

## 預測檢驗

累積到期 1 筆、進行中 34 筆；命中率 100.0%，平均超額報酬 -14.7%。（命中＝看多且跑贏 SPY，或看空且跑輸 SPY）

**影子實驗**（只評分、不影響交易）：panel：到期 3 筆、命中率 100.0%、平均超額 -20.2%。

## 市場概況

| 指數 | 收盤 | 1 日 | 1 月 | 3 月 | 距 200 日均線 |
|---|---:|---:|---:|---:|---:|
| SPY | 754.35 | +0.3% | -2.6% | -1.8% | +3.8% |
| QQQ | 685.28 | +0.6% | -9.4% | -4.4% | +0.9% |

## 量化初篩 Top 30

前 15 檔的產業分布：Health Care 5、Information Technology 5、Energy 4、Industrials 1。

| # | 代號 | 公司 | 產業 | 分數 | 收盤 | 1 日 | 1 月 | 3 月 | 12-1 月 | 年化波動 | RSI |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **MPC** | Marathon Petroleum | Energy | 1.33 | 427.34 | -0.7% | -1.4% | +43.9% | +126.1% | 37% | 44 |
| 2 | **VLO** | Valero Energy | Energy | 1.26 | 387.65 | +1.6% | -7.6% | +28.2% | +152.5% | 41% | 42 |
| 3 | **MRNA** | Moderna | Health Care | 1.13 | 228.44 | +3.4% | +12.4% | +306.1% | +648.2% | 232% | 60 |
| 4 | **PSX** | Phillips 66 | Energy | 1.11 | 271.94 | -1.1% | +0.8% | +35.0% | +104.0% | 33% | 47 |
| 5 | **RVTY** | Revvity | Health Care | 1.08 | 163.48 | +7.8% | +3.9% | +42.2% | +68.5% | 41% | 61 |
| 6 | **CRL** | Charles River Laboratories | Health Care | 0.98 | 351.87 | +3.9% | +13.2% | +35.0% | +72.6% | 42% | 61 |
| 7 | **ILMN** | Illumina, Inc. | Health Care | 0.91 | 238.21 | +5.1% | -18.9% | +19.2% | +137.7% | 68% | 41 |
| 8 | **MU** | Micron Technology | Information Technology | 0.91 | 855.10 | +2.6% | -19.6% | -4.2% | +375.9% | 56% | 40 |
| 9 | **APA** | APA Corporation | Energy | 0.84 | 47.77 | -2.2% | +9.5% | +38.5% | +98.1% | 39% | 49 |
| 10 | **AMD** | Advanced Micro Devices | Information Technology | 0.79 | 483.90 | +3.7% | -23.4% | +0.4% | +146.7% | 61% | 38 |
| 11 | **WST** | West Pharmaceutical Services | Health Care | 0.77 | 406.99 | -0.2% | +8.0% | +15.9% | +34.0% | 20% | 69 |
| 12 | **TWLO** | Twilio | Information Technology | 0.73 | 213.77 | +3.0% | -29.0% | +10.6% | +123.1% | 68% | 35 |
| 13 | **EXPD** | Expeditors International | Industrials | 0.72 | 204.31 | +1.9% | +5.2% | +12.6% | +60.9% | 19% | 69 |
| 14 | **HPE** | Hewlett Packard Enterprise | Information Technology | 0.72 | 53.10 | +3.7% | -22.3% | +0.0% | +185.0% | 70% | 39 |
| 15 | **TXN** | Texas Instruments | Information Technology | 0.71 | 312.49 | +3.5% | +6.5% | +13.1% | +85.7% | 30% | 67 |
| 16 | **CRWD** | CrowdStrike | Information Technology | 0.68 | 244.68 | +1.2% | -10.3% | +16.6% | +100.9% | 70% | 47 |
| 17 | **DELL** | Dell Technologies | Information Technology | 0.68 | 408.40 | +4.0% | -26.0% | -11.6% | +244.0% | 78% | 35 |
| 18 | **ADI** | Analog Devices | Information Technology | 0.61 | 419.79 | +1.7% | +0.2% | +11.5% | +81.2% | 32% | 57 |
| 19 | **TRGP** | Targa Resources | Energy | 0.61 | 298.56 | +1.3% | +4.3% | +15.2% | +89.3% | 32% | 53 |
| 20 | **MRVL** | Marvell Technology | Information Technology | 0.60 | 171.97 | +0.3% | -36.6% | -18.5% | +189.8% | 80% | 29 |
| 21 | **WAT** | Waters Corporation | Health Care | 0.58 | 459.90 | +2.3% | +4.5% | +15.0% | +25.9% | 26% | 57 |
| 22 | **BIIB** | Biogen | Health Care | 0.57 | 248.93 | -0.0% | +11.3% | +20.5% | +44.9% | 28% | 61 |
| 23 | **VEEV** | Veeva Systems | Health Care | 0.53 | 303.21 | -1.2% | +7.0% | +42.0% | -2.7% | 43% | 52 |
| 24 | **LITE** | Lumentum | Information Technology | 0.53 | 680.16 | -0.6% | -37.7% | -17.7% | +441.6% | 97% | 34 |
| 25 | **COP** | ConocoPhillips | Energy | 0.51 | 144.40 | -1.7% | +12.5% | +26.4% | +49.1% | 30% | 53 |
| 26 | **NTAP** | NetApp | Information Technology | 0.50 | 190.78 | +3.0% | -14.6% | +2.5% | +92.5% | 49% | 39 |
| 27 | **GILD** | Gilead Sciences | Health Care | 0.50 | 167.47 | -1.7% | +15.8% | +27.8% | +23.7% | 26% | 68 |
| 28 | **STX** | Seagate Technology | Information Technology | 0.50 | 606.38 | +2.1% | -31.6% | -27.6% | +248.7% | 71% | 34 |
| 29 | **CNC** | Centene Corporation | Health Care | 0.50 | 67.48 | +1.4% | +4.9% | +0.7% | +81.8% | 32% | 50 |
| 30 | **LLY** | Lilly (Eli) | Health Care | 0.49 | 1,409.38 | -0.1% | +23.3% | +20.6% | +33.3% | 30% | 76 |

分數 = 各因子橫斷面 z-score 的加權和：mom_12_1 30%, mom_3m 20%, rev_1m 10%, low_vol 15%, trend 15%, volume_surge 10%。

## 資料品質

- 股票池：520 檔；取得完整歷史：515 檔；通過流動性篩選：513 檔
- 篩選門檻：股價 ≥ $5，20 日平均成交金額 ≥ $20M
- ML 分數：無法取得（could not download output of imbcjack/rags2riches-ml: Traceback (most recent call last): File "<frozen runpy>", line 189, in _run_module_as_main File "<frozen runpy>", line 148, in _get_module_details）

---
產生時間：2026-11-04 12:27 UTC
