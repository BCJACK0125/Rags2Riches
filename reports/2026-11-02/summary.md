# 美股每日報告 2026-11-02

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
| AI 基金 | $98,736 | -0.1% | -1.3% | +0.2% | -1.3% | — | 2 檔 / 現金 77.4% |
| 純量化基金 | $95,586 | -4.4% | -4.4% | -3.0% | -4.4% | — | 10 檔 / 現金 1.7% |
| SPY（對標） | $98,539 | — | -1.5% | — | — | — | — |

Sharpe 等比率需累積至少 20 個交易日才會顯示。

### AI 基金：今日開盤成交

| 代號 | 買賣 | 股數 | 價格 | 金額 | 已實現損益 | 理由 |
|---|---|---:|---:|---:|---:|---|
| SPY | SELL | 6 | 759.45 | $4,557 | $-54 | 風險趨避環境下作為核心防禦部位取代個股曝險，但較前日小幅下修以提高現金緩衝因應VIX走高與殖利率壓力。 |
| AMD | SELL | 3 | 510.71 | $1,532 | $-187 | 停損觸發（收盤 504.80 ≤ 516.00） |
| MU | SELL | 3 | 890.54 | $2,672 | $-232 | 停損觸發（收盤 884.74 ≤ 900.00） |

### 純量化基金：今日開盤成交

| 代號 | 買賣 | 股數 | 價格 | 金額 | 已實現損益 | 理由 |
|---|---|---:|---:|---:|---:|---|
| MU | BUY | 11 | 890.54 | $9,796 | $0 | 量化排名 #4 |
| MPC | BUY | 22 | 437.72 | $9,630 | $0 | 量化排名 #1 |
| DELL | BUY | 23 | 423.00 | $9,729 | $0 | 量化排名 #9 |
| VLO | BUY | 25 | 392.68 | $9,817 | $0 | 量化排名 #2 |
| CRL | BUY | 27 | 368.42 | $9,947 | $0 | 量化排名 #7 |
| PSX | BUY | 35 | 280.33 | $9,812 | $0 | 量化排名 #5 |
| ILMN | BUY | 42 | 236.01 | $9,912 | $0 | 量化排名 #6 |
| MRNA | BUY | 44 | 224.16 | $9,863 | $0 | 量化排名 #3 |
| EXPD | BUY | 49 | 200.96 | $9,847 | $0 | 量化排名 #21 |
| MRVL | BUY | 52 | 191.56 | $9,961 | $0 | 量化排名 #10 |

## 記憶與待辦

**觀察名單觸發**

- LITE：收盤 684.40 ≤ 840.00（原因：財報後觀察能否站穩900以上確認反轉，或跌破840確認弱勢，併購進展明朗後再評估進場）
- RVTY：收盤 151.60 ≤ 156.22（原因：若財報後股價站穩支撐（156.22附近）且成長數據驗證加速趨勢，可重新評估買入；若財報不如預期導致跌破154.5停損位，則論點失效應避開。）
- MU：收盤 833.59 ≤ 856.00（原因：若股價於822-856支撐區止穩並量縮反彈，或站回960(SMA20)之上確立動能反轉，基本面低估值故事未變，可重新評估買進；跌破856則需留意746支撐風險）
- APA：收盤 48.82 ≤ 50.00（原因：若財報後股價拉回至支撐區且技術指標降溫，或分析師上調目標價至55元以上確認基本面動能，可重新評估買進）
- MRVL：收盤 171.41 ≤ 182.55（原因：若股價站穩244重新確立多頭動能，或在182.55支撐不破並出現止跌訊號，或財報後併購不確定性解除，可重新評估買入）

完整清單：`memory/watchlist.yaml`、`memory/todo.md`。

## 預測檢驗

累積到期 1 筆、進行中 34 筆；命中率 100.0%，平均超額報酬 -14.7%。（命中＝看多且跑贏 SPY，或看空且跑輸 SPY）

**影子實驗**（只評分、不影響交易）：panel：到期 3 筆、命中率 100.0%、平均超額 -20.2%。

今日到期：

| 日期 | 代號 | 評等 | 信心 | 報酬 | SPY | 超額 | 命中 |
|---|---|---|---:|---:|---:|---:|---|
| 2026-10-26 | ILMN | 避開 | 2 | -16.4% | -1.7% | -14.7% | ✅ |

## 市場概況

| 指數 | 收盤 | 1 日 | 1 月 | 3 月 | 距 200 日均線 |
|---|---:|---:|---:|---:|---:|
| SPY | 752.10 | -0.5% | -2.3% | -2.3% | +3.6% |
| QQQ | 681.09 | -1.4% | -9.1% | -5.8% | +0.4% |

## 量化初篩 Top 30

前 15 檔的產業分布：Health Care 5、Information Technology 5、Energy 4、Industrials 1。

| # | 代號 | 公司 | 產業 | 分數 | 收盤 | 1 日 | 1 月 | 3 月 | 12-1 月 | 年化波動 | RSI |
|---:|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 1 | **MPC** | Marathon Petroleum | Energy | 1.21 | 430.39 | -3.2% | +1.9% | +38.1% | +119.5% | 39% | 46 |
| 2 | **VLO** | Valero Energy | Energy | 1.17 | 381.46 | -4.6% | -6.1% | +23.6% | +143.9% | 42% | 39 |
| 3 | **MRNA** | Moderna | Health Care | 1.14 | 220.83 | -0.4% | +16.2% | +287.5% | +575.2% | 232% | 57 |
| 4 | **PSX** | Phillips 66 | Energy | 1.07 | 275.04 | -2.8% | +4.0% | +34.3% | +98.7% | 34% | 49 |
| 5 | **CRL** | Charles River Laboratories | Health Care | 1.00 | 338.54 | -5.8% | +16.7% | +44.6% | +62.0% | 42% | 56 |
| 6 | **ILMN** | Illumina, Inc. | Health Care | 0.93 | 226.58 | -4.0% | -17.0% | +11.6% | +175.8% | 67% | 36 |
| 7 | **RVTY** | Revvity | Health Care | 0.91 | 151.60 | -3.4% | +0.1% | +36.2% | +66.8% | 38% | 47 |
| 8 | **MU** | Micron Technology | Information Technology | 0.87 | 833.59 | -5.8% | -22.4% | -6.6% | +380.3% | 56% | 37 |
| 9 | **TWLO** | Twilio | Information Technology | 0.81 | 207.60 | +1.3% | -29.5% | +7.0% | +161.0% | 68% | 32 |
| 10 | **APA** | APA Corporation | Energy | 0.81 | 48.82 | -7.6% | +12.3% | +37.1% | +99.6% | 42% | 53 |
| 11 | **WST** | West Pharmaceutical Services | Health Care | 0.74 | 407.88 | -1.1% | +11.8% | +17.0% | +31.4% | 21% | 70 |
| 12 | **HPE** | Hewlett Packard Enterprise | Information Technology | 0.69 | 51.19 | -7.1% | -26.2% | -2.0% | +189.1% | 70% | 35 |
| 13 | **EXPD** | Expeditors International | Industrials | 0.66 | 200.56 | +0.9% | +4.2% | +10.5% | +61.8% | 19% | 62 |
| 14 | **TXN** | Texas Instruments | Information Technology | 0.65 | 302.02 | +0.4% | +3.3% | +7.0% | +87.8% | 30% | 62 |
| 15 | **CRWD** | CrowdStrike | Information Technology | 0.64 | 241.81 | -3.4% | -10.5% | +14.5% | +100.5% | 71% | 45 |
| 16 | **DELL** | Dell Technologies | Information Technology | 0.63 | 392.78 | -7.4% | -30.1% | -15.8% | +252.6% | 78% | 32 |
| 17 | **AMD** | Advanced Micro Devices | Information Technology | 0.63 | 466.84 | -7.5% | -26.4% | -10.0% | +148.7% | 61% | 34 |
| 18 | **MRVL** | Marvell Technology | Information Technology | 0.60 | 171.41 | -12.7% | -37.0% | -21.6% | +207.9% | 81% | 29 |
| 19 | **CNC** | Centene Corporation | Health Care | 0.59 | 66.53 | -2.8% | +5.6% | +3.8% | +79.9% | 32% | 47 |
| 20 | **IFF** | International Flavors & Fragrances | Materials | 0.59 | 94.63 | +1.7% | +14.8% | +17.5% | +33.5% | 21% | 70 |
| 21 | **BIIB** | Biogen | Health Care | 0.58 | 249.01 | -1.8% | +13.2% | +19.5% | +47.0% | 28% | 61 |
| 22 | **ADI** | Analog Devices | Information Technology | 0.58 | 412.85 | -1.0% | -1.0% | +8.9% | +81.4% | 32% | 54 |
| 23 | **LLY** | Lilly (Eli) | Health Care | 0.56 | 1,410.99 | -0.5% | +23.5% | +26.7% | +36.2% | 31% | 76 |
| 24 | **TRGP** | Targa Resources | Energy | 0.56 | 294.73 | -6.4% | +5.0% | +12.5% | +89.9% | 33% | 50 |
| 25 | **VEEV** | Veeva Systems | Health Care | 0.54 | 307.00 | -1.9% | +12.3% | +44.9% | -4.1% | 43% | 56 |
| 26 | **EG** | Everest Group | Financials | 0.53 | 417.72 | +1.6% | +13.4% | +13.8% | +21.2% | 21% | 71 |
| 27 | **ZBRA** | Zebra Technologies | Information Technology | 0.51 | 361.13 | -0.0% | -3.9% | -2.1% | +43.8% | 26% | 40 |
| 28 | **GILD** | Gilead Sciences | Health Care | 0.51 | 170.33 | -0.2% | +17.7% | +26.6% | +25.2% | 26% | 74 |
| 29 | **MRK** | Merck & Co. | Health Care | 0.50 | 148.36 | -0.8% | +2.8% | +16.6% | +72.2% | 36% | 55 |
| 30 | **LITE** | Lumentum | Information Technology | 0.50 | 684.40 | -18.6% | -36.9% | -19.4% | +442.4% | 98% | 34 |

分數 = 各因子橫斷面 z-score 的加權和：mom_12_1 30%, mom_3m 20%, rev_1m 10%, low_vol 15%, trend 15%, volume_surge 10%。

## 資料品質

- 股票池：520 檔；取得完整歷史：515 檔；通過流動性篩選：513 檔
- 篩選門檻：股價 ≥ $5，20 日平均成交金額 ≥ $20M
- ML 分數：無法取得（could not download output of imbcjack/rags2riches-ml: Traceback (most recent call last): File "<frozen runpy>", line 189, in _run_module_as_main File "<frozen runpy>", line 148, in _get_module_details）

---
產生時間：2026-11-03 03:35 UTC
