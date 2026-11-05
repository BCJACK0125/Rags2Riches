# 美股每日報告 2026-11-04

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
| AI 基金 | $98,964 | +0.2% | -1.0% | -1.5% | -1.3% | — | 2 檔 / 現金 77.2% |
| 純量化基金 | $93,498 | -4.2% | -6.5% | -7.0% | -6.5% | — | 10 檔 / 現金 1.8% |
| SPY（對標） | $100,466 | — | +0.5% | — | — | — | — |

Sharpe 等比率需累積至少 20 個交易日才會顯示。

### AI 基金：下個交易日開盤調整

| 代號 | 目前權重 | 目標權重 | 理由 |
|---|---:|---:|---|
| PSX | 2.6% | 0.0% | 停損觸發（收盤 259.63 ≤ 267.00） |

## 記憶與待辦

**觀察名單觸發**

- MPC：收盤 392.68 ≤ 410.00；到達日期 2026-11-04（原因：財報後若股價站穩SMA20(458)之上且獲利/利潤率未惡化，可考慮逢低介入；若跌破SMA50(418)則確認趨勢轉弱應避開）
- MRNA：收盤 258.38 ≥ 245.81（原因：財報後觀察是否站穩SMA20支撐確認反轉向上，或跌破190確認空頭延續）
- CRL：收盤 326.29 ≤ 330.00；到達日期 2026-11-04（原因：財報後若確認營收成長轉正、獲利明顯改善，且股價回測310-330支撐不破、站穩350以上整理，可重新評估轉偏多；若僅是情緒性噴發無基本面佐證則維持規避）
- DELL：收盤 372.36 ≤ 388.00（原因：11/24財報為關鍵催化，技術結構全面破壞但估值低廉，待財報後確認毛利率與訂單再評估）

**今日到期待辦**

- 2026-11-03 MPC財報後檢視：若回測支撐且基本面無虞，評估小倉位逢低介入（`t-d26507`）
- 2026-11-03 檢視AMD（已降至2%）與MPC財報反應，依停損/停利調整部位（`t-1a0062`）
- 2026-11-03 AMD與MPC財報公布，檢視是否觸及stop/target並決定部位去留（`t-32f289`）
- 2026-11-04 追蹤市場廣度指標（50日/200日均線上股票比例）是否回升，作為重新布局個股的前提條件（`t-038ce8`）
- 2026-11-03 檢視AMD、MPC、RVTY財報結果，依既有停損/目標與watchlist條件重新評估部位（`t-6f9723`）
- 2026-11-04 檢視CRL財報與PSX技術面：若確認守穩SMA50(263.44)則評估加碼至max_weight 5%；若確認跌破則減碼至2%或出場，不在技術面未明時提前調整（`t-22296e`）
- 2026-11-03 檢視MPC財報結果，若站穩20日線且獲利未惡化可評估逢低介入，否則維持avoid（`t-5e0103`）
- 2026-11-04 檢視APA、CRL財報反應，確認是否觸發停損或轉機訊號（`t-2b057a`）

完整清單：`memory/watchlist.yaml`、`memory/todo.md`。

## 預測檢驗

累積到期 2 筆、進行中 33 筆；命中率 100.0%，平均超額報酬 -17.8%。（命中＝看多且跑贏 SPY，或看空且跑輸 SPY）

**影子實驗**（只評分、不影響交易）：panel：到期 4 筆、命中率 100.0%、平均超額 -20.3%。

今日到期：

| 日期 | 代號 | 評等 | 信心 | 報酬 | SPY | 超額 | 命中 |
|---|---|---|---:|---:|---:|---:|---|
| 2026-10-28 | ILMN | 避開 | 3 | -21.6% | -0.7% | -20.8% | ✅ |

## 市場概況

| 指數 | 收盤 | 1 日 | 1 月 | 3 月 | 距 200 日均線 |
|---|---:|---:|---:|---:|---:|
| SPY | 766.81 | +1.7% | -1.6% | +0.0% | +5.5% |
| QQQ | 691.95 | +1.0% | -8.9% | -3.1% | +1.8% |

## 量化初篩 Top 30

前 15 檔的產業分布：Health Care 6、Information Technology 5、Energy 3、Industrials 1。

| # | 代號 | 公司 | 產業 | 分數 | 收盤 | 1 日 | 1 月 | 3 月 | 12-1 月 | 年化波動 | RSI |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **VLO** | Valero Energy | Energy | 1.06 | 365.34 | -5.8% | -12.9% | +20.6% | +149.5% | 42% | 36 |
| 2 | **MPC** | Marathon Petroleum | Energy | 1.03 | 392.68 | -8.1% | -9.2% | +31.6% | +124.5% | 40% | 35 |
| 3 | **MRNA** | Moderna | Health Care | 0.99 | 258.38 | +13.1% | +37.8% | +379.7% | +652.5% | 233% | 68 |
| 4 | **PSX** | Phillips 66 | Energy | 0.93 | 259.63 | -4.5% | -3.8% | +27.0% | +101.4% | 33% | 40 |
| 5 | **RVTY** | Revvity | Health Care | 0.89 | 159.43 | -2.5% | +4.0% | +39.6% | +65.2% | 41% | 56 |
| 6 | **AMD** | Advanced Micro Devices | Information Technology | 0.81 | 488.78 | +1.0% | -24.7% | -0.1% | +150.1% | 61% | 39 |
| 7 | **CRL** | Charles River Laboratories | Health Care | 0.74 | 326.29 | -7.3% | +7.0% | +22.9% | +70.5% | 45% | 50 |
| 8 | **MU** | Micron Technology | Information Technology | 0.73 | 795.23 | -7.0% | -23.9% | -9.8% | +345.9% | 58% | 35 |
| 9 | **WST** | West Pharmaceutical Services | Health Care | 0.71 | 408.78 | +0.4% | +9.7% | +17.3% | +33.6% | 20% | 70 |
| 10 | **CNC** | Centene Corporation | Health Care | 0.71 | 76.01 | +12.6% | +17.6% | +18.4% | +87.3% | 40% | 68 |
| 11 | **ILMN** | Illumina, Inc. | Health Care | 0.67 | 226.54 | -4.9% | -17.2% | +16.9% | +128.0% | 69% | 38 |
| 12 | **TXN** | Texas Instruments | Information Technology | 0.67 | 311.49 | -0.3% | +5.3% | +12.4% | +87.2% | 30% | 66 |
| 13 | **HPE** | Hewlett Packard Enterprise | Information Technology | 0.65 | 50.09 | -5.7% | -28.9% | -4.2% | +192.9% | 71% | 35 |
| 14 | **EXPD** | Expeditors International | Industrials | 0.65 | 197.69 | -3.2% | +3.1% | +10.7% | +58.3% | 20% | 53 |
| 15 | **MRVL** | Marvell Technology | Information Technology | 0.61 | 159.80 | -7.1% | -44.3% | -24.1% | +218.1% | 81% | 27 |
| 16 | **APA** | APA Corporation | Energy | 0.60 | 44.49 | -6.9% | +1.4% | +22.4% | +100.7% | 41% | 40 |
| 17 | **DELL** | Dell Technologies | Information Technology | 0.58 | 372.36 | -8.8% | -35.0% | -14.8% | +261.8% | 80% | 31 |
| 18 | **CRWD** | CrowdStrike | Information Technology | 0.57 | 241.00 | -1.5% | -13.6% | +16.2% | +102.1% | 70% | 45 |
| 19 | **WAT** | Waters Corporation | Health Care | 0.53 | 467.60 | +1.7% | +7.1% | +17.0% | +26.3% | 26% | 60 |
| 20 | **TWLO** | Twilio | Information Technology | 0.53 | 213.50 | -0.1% | -23.9% | +10.5% | +106.0% | 68% | 34 |
| 21 | **ADI** | Analog Devices | Information Technology | 0.53 | 406.24 | -3.2% | -3.4% | +8.0% | +82.3% | 33% | 50 |
| 22 | **ABBV** | AbbVie | Health Care | 0.52 | 294.83 | +3.1% | +11.2% | +21.6% | +28.8% | 21% | 66 |
| 23 | **VTRS** | Viatris | Health Care | 0.52 | 19.22 | +1.6% | +9.6% | +18.9% | +72.5% | 24% | 64 |
| 24 | **KDP** | Keurig Dr Pepper | Consumer Staples | 0.52 | 36.79 | +5.9% | +18.2% | +22.0% | +20.6% | 32% | 66 |
| 25 | **GILD** | Gilead Sciences | Health Care | 0.51 | 174.48 | +4.2% | +21.0% | +34.1% | +21.1% | 27% | 73 |
| 26 | **SWK** | Stanley Black & Decker | Industrials | 0.50 | 118.33 | +13.1% | +31.5% | +18.1% | +41.4% | 36% | 83 |
| 27 | **BDX** | Becton Dickinson | Health Care | 0.49 | 209.19 | +5.6% | +16.0% | +18.8% | +32.6% | 25% | 75 |
| 28 | **EG** | Everest Group | Financials | 0.48 | 421.30 | +2.6% | +14.8% | +14.4% | +19.1% | 21% | 69 |
| 29 | **TRGP** | Targa Resources | Energy | 0.46 | 285.00 | -4.5% | +0.1% | +6.7% | +85.8% | 34% | 45 |
| 30 | **TGT** | Target Corporation | Consumer Staples | 0.46 | 163.10 | +5.6% | +5.7% | +11.7% | +75.6% | 31% | 61 |

分數 = 各因子橫斷面 z-score 的加權和：mom_12_1 30%, mom_3m 20%, rev_1m 10%, low_vol 15%, trend 15%, volume_surge 10%。

## 資料品質

- 股票池：520 檔；取得完整歷史：515 檔；通過流動性篩選：513 檔
- 篩選門檻：股價 ≥ $5，20 日平均成交金額 ≥ $20M
- ML 分數：無法取得（could not download output of imbcjack/rags2riches-ml: Traceback (most recent call last): File "<frozen runpy>", line 189, in _run_module_as_main File "<frozen runpy>", line 148, in _get_module_details）

---
產生時間：2026-11-05 02:40 UTC
