# Rags2Riches 實作計畫

> 每個美股交易日自動執行：量化初篩 → 多 AI 角色辯論 → 產出選股與觀察名單 → 用一檔「紙上基金」記錄績效，並把報告、辯論過程、記憶與待辦寫回 repo，再寄 Email 摘要。
>
> 本專案只做研究與紙上交易，不接券商、不自動下單，所有輸出都不是投資建議。

最後更新：2026-10-18

## 實作狀態

P0–P5 都已實作完成（2026-10-18）。操作方式見 [SETUP.md](SETUP.md)。與原計畫不同的地方：

| 原計畫 | 實際做法 | 原因 |
|---|---|---|
| 直接把 TradingAgents 當套件用 | 自己實作同樣的角色流程（`src/rags2riches/agents/`） | Kaggle proxy 不接受 TradingAgents 會送的部分參數（如 temperature）；自己寫才能控制 token 與預算，而且同一份程式能搬到 Kaggle / Colab 用本地模型跑 |
| Nasdaq-100 成分股從維基百科抓 | 改用 Nasdaq 官方 API | 維基百科頁面已拿掉成分股表格 |
| 新聞用 yfinance / Finnhub | yfinance → Finnhub（選用）→ Google News RSS | yfinance 新聞接口目前回傳空的 |
| AI 基金閒置資金放現金 | 可持有 SPY / QQQ 當核心部位 | 避免現金拖累讓 AI 基金和全額投資的對照組不公平；超額報酬直接反映選股 |
| 辯論只有分析師 → 多空 → 研究主管 → 風控 | 另加總經分析師、不同模型家族的二審、組合風險委員會，以及只作影子紀錄的大師評審團 | 搜尋到的資料（未能回到原始論文驗證）顯示資料品質和資訊切分的影響大於辯論人數，對抗式辯論甚至可能降低準確率；所以優先補資訊與獨立意見，不確定有效的角色一律先影子記錄 |
| 總經結論餵給每個角色 | 2026-12-24 起，多空辯論看不到總經結論；研究主管要先給「跑贏 SPY 的機率」，評等必須與機率一致；總經只用來決定部位與總曝險 | 評等比的是相對 SPY，但 12 月有 94% 的「避開」把大盤當理由；到 12/15 為止，買進預測 20 次只中 5 次。比較績效時，請把這天前後分開看 |
| 到期待辦每天最多研究 4 檔，沒排到的由 CIO 自行展延 | 2026-12-24 起，沒研究到的個股待辦由系統保留並優先排到下一個交易日；ETF 研究待辦自動結案；CIO 修訂時也會收到完整規則；風控不再用過去命中率縮小部位 | DELL 從 11 月起反覆展延、XLP 不在研究範圍內；CIO 修訂的那次呼叫沒有附上規則，所以誤以「沒有研究」拒絕 QQQ；命中率在估計機率時已反映過 |
| 研究主管每檔判斷一次 | 2026-12-24 起判斷 3 次，採用機率為中位數的那一份結論；預算剩不到 $0.8 時只判斷一次，保留給 CIO | 重跑 12/23 的 3 檔買進（約 56%），沒有一檔維持買進，單次結果很接近雜訊。比較績效時，請把這天前後分開看 |
| GitHub Pages 儀表板 | `README.md` + `reports/dashboard/nav.png` 每日更新 | 私有 repo 的 Pages 需要付費方案 |
| 因子挖掘直接用 RD-Agent | 自己實作安全 DSL + IC 回測（`src/rags2riches/research/`） | LLM 寫的因子只能用白名單函數，不會執行任意程式碼 |

---

## 1. 已確定的決策

| 項目 | 決定 |
|---|---|
| 市場 | 美股（股票池：S&P 500 ∪ Nasdaq-100，約 520 檔，之後可擴充） |
| Repo | 私有（GitHub Actions 每月 2,000 免費分鐘，需控管用量，見 §9） |
| 通知 | Email（Gmail SMTP + App Password） |
| LLM 主力 | Kaggle Model Proxy（Kaggle AI 額度） |
| GPU | Kaggle（2×T4，約 30 h/週）；Colab **免費帳號**作為最後的退路 |
| 績效 | 紙上基金：每日淨值、對標 SPY，像基金經理人一樣出績效報告與月報 |

---

## 2. 參考專案與我們借用的部分

| 專案 | 狀態 | 借用什麼 |
|---|---|---|
| [TradingAgents](https://github.com/TauricResearch/TradingAgents)（TauricResearch） | 開源、持續維護（v0.3.x） | **直接當套件用**。分析師（基本面 / 新聞 / 情緒 / 技術）→ 多空研究員辯論 → 交易員 → 風控 → 投組經理。支援 `llm_provider: "openai_compatible"` + `backend_url`，可直接接 Kaggle proxy。內建 reflect/記憶機制。 |
| [QuantAgent / QuantHarness](https://github.com/Y-Research-SBU/QuantAgent) | 開源 | 參考它的技術面 agent 分工（Indicator / Pattern / Trend / Risk），補強短線訊號。 |
| AlphaCrafter（[arXiv 2605.05580](https://arxiv.org/abs/2605.05580)） | 只有論文 | 借架構：Miner（擴充因子池）→ Screener（依市場狀態組合因子）→ Trader（風控下轉成部位）。我們自己實作精簡版。 |
| [RD-Agent](https://github.com/microsoft/RD-Agent) + [Qlib](https://github.com/microsoft/qlib)（Microsoft） | 開源 | P4 的 LLM 因子挖掘迴圈：提出因子 → 寫程式 → 回測 → 回饋。先參考設計，不一開始就整包引入（太重）。 |
| [ai-hedge-fund](https://github.com/virattt/ai-hedge-fund)（virattt） | 開源 | 參考「投資大師人格」agent（Buffett、Lynch 等）和投組經理 / 風控的部位上限寫法。 |
| [Kronos](https://github.com/shiyu-coder/Kronos)（K 線基礎模型，AAAI 2026） | 開源、MIT | P3 在 Kaggle GPU 上做 K 線預測，產出量化分數之一。 |

---

## 3. 系統架構

```
GitHub Actions（調度者，CPU）
│
├─ Stage 0  資料      收盤行情、基本面、新聞、總經 → 快取在 data/（不進 git 的大檔用 Actions cache）
├─ Stage 1  量化初篩  因子打分 + LightGBM 排序 + Kronos 分數（每週由 Kaggle GPU 產生）
│                      → 從約 520 檔挑出 Top 10~15 進入辯論
├─ Stage 2  多 agent 辯論（LLM）
│             ├─ TradingAgents：每檔完整流程（分析師 → 多空辯論 → 交易員 → 風控）
│             └─ 技術面 agent（QuantAgent 式）補充觀點
├─ Stage 3  投組經理（CIO agent）
│             彙整所有辯論 + 目前持倉 + 記憶 → 決定調倉、觀察名單、帶觸發條件的待辦
├─ Stage 4  紙上基金   用「下一個交易日開盤價」成交，計入成本，更新淨值與績效指標
├─ Stage 5  記憶與檢討  舊預測 N 日後自動打分 → lessons；觸發條件檢查
└─ Stage 6  輸出       commit 報告 / 記憶 / 帳本 → 寄 Email 摘要
```

**為什麼先量化、後 LLM？** Kaggle AI 額度是每天 $10 / 每月 $100。TradingAgents 分析一檔要幾十次 LLM 呼叫，不可能讓 LLM 掃整個股票池。量化初篩便宜又快，LLM 只看最有希望的少數幾檔。這也和 AlphaCrafter 的分工一致。

---

## 4. 紙上基金（基金經理人模式）

會，績效會像一檔基金一樣完整記錄。

### 4.1 基金規則（寫在 `config/fund.yaml`，修改需留紀錄）

- 初始資金：虛擬 $100,000
- 對標指數：SPY（另外追蹤 QQQ）
- 部位限制：單檔 ≤ 10%，單一產業 ≤ 30%，最多 20 檔，允許持有現金
- 只做多（第一版）；之後可評估放空 / 避險
- **成交規則：決策用今天收盤後的資訊，成交價用下一個交易日的開盤價**，避免前視偏差
- 交易成本：每邊 5 bps 滑價 + 手續費 0
- 停損 / 停利：由風控 agent 每檔設定，每日檢查

### 4.2 每日記錄

- `fund/ledger.csv`：每筆交易（日期、代號、買賣、股數、價格、成本、**決策理由連到哪份辯論紀錄**）
- `fund/positions.csv`：當日持倉
- `fund/nav.csv`：每日淨值、現金、SPY 淨值

### 4.3 績效指標（每日更新，月報彙整）

- 累積 / 年化報酬，與 SPY 的超額報酬（alpha）、beta
- 波動率、Sharpe、Sortino、最大回撤（Max Drawdown）、Calmar
- 勝率、平均獲利 / 平均虧損、週轉率
- **歸因**：哪個 agent / 哪類訊號的建議賺錢、哪個賠錢（因為每筆交易都連回辯論紀錄）

### 4.4 對照組（用來判斷 AI 有沒有加分）

同時記錄三條淨值曲線：

1. **AI 基金**：量化初篩 + LLM 辯論 + CIO 決策
2. **純量化基金**：只用 Stage 1 的 Top N 等權重持有，不經 LLM
3. **SPY**：買進持有

如果 AI 基金長期贏不了純量化基金，代表 LLM 辯論在這個設定下沒有加分。這是整個專案最重要的檢驗。

> ⚠️ **只有「往前跑」的紙上交易績效算數。** 用 LLM 回測過去的行情會被模型訓練資料污染（模型可能「記得」後來的走勢），所以 LLM 部分不做歷史回測，只看上線後累積的真實紀錄。量化部分可以正常回測。

### 4.5 基金經理人輸出

- **每日**：Email 摘要（淨值變化、今日調倉與理由、觀察名單觸發）
- **每月**：CIO agent 寫一份「致投資人信」（`reports/monthly/YYYY-MM.md`）：績效、對照組比較、做對與做錯的決策、下個月觀點
- **儀表板**（P4）：淨值曲線、回撤、持倉，用私有 repo 的 Markdown + 圖檔呈現（私有 repo 的 GitHub Pages 需付費方案，所以先用 repo 內的圖檔）

---

## 5. LLM 與 GPU 資源

### 5.1 Kaggle Model Proxy（主力）

- 在 CI 裡執行 `kaggle benchmarks auth`，取得短效的 `MODEL_PROXY_URL` / `MODEL_PROXY_API_KEY`
- OpenAI 相容端點：`$MODEL_PROXY_URL/openapi`
- TradingAgents 設定：`llm_provider=openai_compatible`、`backend_url=$MODEL_PROXY_URL/openapi`
- 預設模型：`google/gemini-3-flash-preview`（quick）。deep 模型待實測成本後再決定。
- 限制：一般帳號每日 $10、每月 $100。**proxy 會先用 max_tokens 預扣最壞情況的費用**，所以每次呼叫都必須設 `max_tokens`。目前 proxy 不支援 `temperature`。
- 用 `kaggle benchmarks quota` 查剩餘額度

> ⚠️ **風險：** 這個額度是為 Kaggle Benchmarks（模型評測）設計的。拿來跑每日選股可能不符合預期用途，上線前要先讀 Kaggle 條款。因此 LLM 層必須做成可替換的（見 5.2）。

### 5.2 LLM 退回鏈（`src/rags2riches/llm/`）

依序嘗試，任何一層失敗或超出預算就換下一層：

1. Kaggle Model Proxy
2. Google AI Studio Gemini API 免費層（`GEMINI_API_KEY`）
3. 在 Kaggle GPU kernel 內用 vLLM 自架開源模型（例如 Qwen 7–14B，2×T4），把整個 Stage 2 打包進 kernel 執行
4. Colab 免費 T4（同一個打包內容，見 5.4）
5. 全部失敗：只發布量化結果，報告標註「今日無 LLM 辯論」，基金不調倉

### 5.3 Kaggle GPU（ML 與 Kronos）

- 每週六由 `weekly_ml.yml` 推送 Kaggle kernel：重訓 LightGBM 排序模型、跑 Kronos 預測整個股票池
- 結果留在 kernel output，**每日流程開始時用 `kaggle kernels output` 下載最新一份**，所以不需要另外開 workflow 輪詢（省 Actions 分鐘數）
- 沿用本機 `kaggle-gpu-kernels` 技能的 `run_jobs.py`：沒有 GPU 就立刻退出、11.3 h 前存檔、.sh 先轉 LF

### 5.4 Colab 免費退路

- 用官方 `google-colab-cli`（Linux，可在 GitHub runner 上跑），OAuth token 放 GitHub Secret
- 只在 Kaggle GPU 不可用時才啟動，而且工作要短（免費 T4 大約 1 小時就會被切斷）
- ⚠️ Colab 官方 FAQ 說免費層優先給互動式使用，非互動 / 批次用途容易被中斷，所以只當最後退路，**不能當主要依賴**
- 不為了繞過配額開新帳號

---

## 6. 資料來源

| 用途 | 主要 | 備援 |
|---|---|---|
| 日 K 行情 | yfinance | Stooq、Alpha Vantage（免費 25 次/日） |
| 基本面 | SEC EDGAR XBRL（免費、官方） | yfinance |
| 新聞 / 情緒 | Finnhub 免費層 | yfinance news、Google News RSS |
| 總經 | FRED | — |
| 交易日曆 | `pandas_market_calendars`（NYSE），休市日跳過 | — |

- yfinance 在雲端 IP 偶爾會被限流，所以要加重試、快取，並在失敗時改用備援來源
- 所有 API key 放 GitHub Secrets

---

## 7. 記憶與待辦

```
memory/
  watchlist.yaml   觀察名單：代號、加入理由、觸發條件、到期日
  todo.md          待辦（人和 AI 都能寫），每項有日期
  lessons.md       檢討學到的教訓（由 Stage 5 自動追加）
  predictions.csv  每個預測：日期、代號、方向、目標價、時間範圍 → 到期後打分
```

`watchlist.yaml` 範例：

```yaml
- ticker: NVDA
  added: 2026-10-20
  reason: "辯論結論：等財報後回檔再進場"
  triggers:
    - type: price_below
      value: 160
    - type: date
      value: 2026-11-19      # 財報日
  expires: 2026-12-31
```

**每次執行的第一步**：檢查今天到期或已觸發的 watchlist 項目與 todo，放進當天議程，讓 CIO agent 處理。這樣「未來某個時刻要關心」的事才會真的被執行。

---

## 8. Repo 結構

```
.github/workflows/
  daily.yml          美股交易日 cron + workflow_dispatch
  weekly_ml.yml      週六推 Kaggle kernel
src/rags2riches/
  data/              抓資料、快取、備援
  screen/            因子、LightGBM 排序
  agents/            TradingAgents 包裝、技術面 agent、CIO agent
  llm/               provider 抽象、退回鏈、預算守門、用量紀錄
  fund/              紙上基金：成交、淨值、績效指標、歸因
  memory/            watchlist / todo / predictions / lessons
  notify/            Email
kaggle/              kernel 範本（run_jobs.py、Kronos 預測腳本）
colab/               Colab 退路腳本
config/              universe.yaml、strategy.yaml、llm.yaml、fund.yaml
reports/
  YYYY-MM-DD/        summary.md、picks.json、debate/<TICKER>.md、usage.json
  monthly/           致投資人信
fund/                ledger.csv、positions.csv、nav.csv、metrics.json
memory/              （見 §7）
docs/PLAN.md         本文件
```

---

## 9. 排程與 Actions 用量

- 美股收盤 16:00 ET = 20:00 UTC（夏令）/ 21:00 UTC（冬令）
- `daily.yml` 在 **週一到週五 22:30 UTC** 執行（台灣時間週二到週六早上 06:30），處理當天剛收盤的美股交易日；休市日由交易日曆判斷後跳過
- GitHub 的 cron 可能延遲，偶爾整次漏掉，所以每天排四次、每週排三次，已完成就跳過（見 SETUP.md）；全部都在美股下一次開盤之前
- 用量估計：每日約 25–40 分鐘 × 每月 22 天 ≈ 550–900 分鐘，低於私有 repo 的 2,000 分鐘
- 每次執行寫入 `reports/<date>/usage.json`（Actions 分鐘、LLM 花費、各 provider 呼叫次數），月報會彙整

### GitHub Secrets 清單

| Secret | 用途 |
|---|---|
| `KAGGLE_USERNAME`、`KAGGLE_KEY` | Kaggle CLI、Model Proxy、GPU kernel |
| `GEMINI_API_KEY` | LLM 退路 2 |
| `FINNHUB_API_KEY`、`ALPHA_VANTAGE_API_KEY`、`FRED_API_KEY` | 資料 |
| `SMTP_USERNAME`、`SMTP_PASSWORD`、`MAIL_TO` | Email（Gmail App Password） |
| `COLAB_OAUTH_TOKEN` | Colab 退路（P3 才需要） |

**絕不 commit** `kaggle.json`、`.env` 或任何 token。

---

## 10. 分階段實作

| 階段 | 內容 | 完成標準 |
|---|---|---|
| **P0 骨架** | 目錄結構、`daily.yml`（cron + 手動觸發）、交易日曆、抓資料、簡單因子初篩、自動 commit 報告、Email 寄送。**不用 LLM** | Action 每個交易日自動產出報告、commit，並寄出 Email |
| **P1 紙上基金** | `fund/`：成交規則、淨值、績效指標；純量化基金與 SPY 對照組先開始累積紀錄 | `nav.csv` 每天更新，Email 附上淨值與指標 |
| **P2 LLM 辯論** | CI 內 `kaggle benchmarks auth`；TradingAgents 接 proxy；先跑 Top 3；**實測每檔成本**；預算守門；退回鏈第 1–2 層；CIO agent 決定 AI 基金調倉 | 每天有辯論紀錄、AI 基金開始交易、花費有紀錄 |
| **P3 記憶與檢討** | watchlist / todo / predictions / lessons；觸發條件檢查；預測打分；歸因；月報 | 能回答「上個月哪類建議賺錢、勝率多少」 |
| **P4 GPU / ML** | `weekly_ml.yml`：Kaggle kernel 跑 LightGBM 重訓 + Kronos；退回鏈第 3–4 層（Kaggle 自架模型、Colab 免費） | ML 分數併入 Stage 1；proxy 停用時流程仍能跑完 |
| **P5 因子挖掘** | 每週 LLM 提出新因子 → 回測 IC → 有效的才加入因子池（AlphaCrafter Miner / RD-Agent 概念）；儀表板圖檔 | 因子池有版本紀錄、會自己演化 |

紙上基金（P1）排在 LLM（P2）前面，是為了讓純量化對照組越早開始累積紀錄越好。

---

## 11. 已知風險

| 風險 | 對策 |
|---|---|
| Kaggle proxy 用途與條款不符，或額度政策改變 | 可替換的 LLM 層、退回鏈、預算守門 |
| yfinance 被限流 | 快取、重試、備援資料源 |
| LLM 輸出不穩定（不支援 temperature） | 結構化輸出（JSON schema）、決策與理由分開存、同一檔的多空結論不一致時標記 |
| 回測被 LLM 訓練資料污染 | LLM 只看往前跑的紙上績效（§4.4） |
| Colab 免費層中斷 | 只當最後退路、短工作 |
| Actions 分鐘超用 | `usage.json` 監控，必要時降低辯論檔數 |
| 私密資訊外洩 | 全部放 Secrets，`.gitignore` 排除 `.env`、`kaggle.json` |

---

## 參考資料

- [Kaggle Model Proxy SDK（kaggle-benchmarks）](https://github.com/Kaggle/kaggle-benchmarks)
- [kaggle-cli benchmarks 文件](https://github.com/Kaggle/kaggle-cli/blob/main/docs/benchmarks.md)
- [AI 額度金額（kaggle-benchmarks issue #76）](https://github.com/Kaggle/kaggle-benchmarks/issues/76)
- [TradingAgents](https://github.com/TauricResearch/TradingAgents)
- [QuantAgent 論文](https://arxiv.org/html/2509.09995v3)
- [AlphaCrafter 論文](https://arxiv.org/abs/2605.05580)
- [R&D-Agent-Quant 論文](https://arxiv.org/html/2505.15155v2)
- [Kronos](https://github.com/shiyu-coder/Kronos)
- [Colab FAQ（免費層使用限制）](https://research.google.com/colaboratory/faq.html)
