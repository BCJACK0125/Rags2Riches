# 設定與操作手冊

## GitHub Secrets

repo → **Settings → Secrets and variables → Actions → New repository secret**

| Secret | 必要 | 用途 |
|---|---|---|
| `KAGGLE_USERNAME`、`KAGGLE_KEY` | ✅ | Kaggle Model Proxy（LLM）、ML kernel、GPU 退路。值在 `~/.kaggle/kaggle.json` |
| `SMTP_USERNAME`、`SMTP_PASSWORD`、`MAIL_TO` | ✅ | Email。密碼用 Gmail 應用程式密碼 |
| `GEMINI_API_KEY` | 選用 | LLM 退回鏈第 2 層（Google AI Studio 免費 key） |
| `FINNHUB_API_KEY` | 選用 | 個股新聞來源（沒有時改用 Google News RSS） |
| `YOUTUBE_CLIENT_ID`、`YOUTUBE_CLIENT_SECRET`、`YOUTUBE_REFRESH_TOKEN` | 選用 | 自動上傳影片到 YouTube，由授權程式寫入（見 [YOUTUBE_SETUP.md](YOUTUBE_SETUP.md)） |
| `COLAB_CLI_CONFIG` | 選用 | LLM 退回鏈最後一層：免費 Colab T4（見下方） |

## 排程

| Workflow | 時間（UTC） | 台灣時間 | 內容 |
|---|---|---|---|
| `daily` | 週一至週五 22:30（另有隔日 00:30、02:30、04:30 重試） | 週二至週六早上 06:30 | 分析剛收盤的美股交易日（台灣時間的前一天），更新基金、記憶、報告，寄 Email |
| `weekly` | 週六 06:00（另有 09:00、12:00 重試） | 下午 14:00 | 推送 Kaggle ML kernel（LightGBM + Kronos；GPU 排隊超過 45 分鐘就改用 CPU）、LLM 因子挖掘 |

**重試機制**：GitHub 的排程偶爾會延遲或漏掉，所以每個 workflow 都排了多次：`daily` 在 22:30、00:30、02:30、04:30 UTC（台灣 06:30、08:30、10:30、12:30），`weekly` 在 06:00、09:00、12:00 UTC。每次嘗試開頭都會檢查是否已完成，已完成就立刻結束，不跑也不寄信，只花不到一分鐘的 Actions 時間。

- 前一次嘗試若中途失敗（資料抓不到、commit 失敗等），後一次會從頭重做。
- 基金計算已完成、但 LLM 階段失敗或沒執行時，後一次會**只補跑 LLM**（條件：這天還沒有 LLM 紀錄、AI 基金還沒處理更新的交易日、下一個交易日還沒開盤）。週末重跑週五也適用，因為中間沒有開盤，結果與當天晚上跑的一樣。
- 失敗通知信只在最後一次嘗試仍失敗時才寄；前面失敗、後面成功不會收到警告。

兩個都能在 **Actions → 選 workflow → Run workflow** 手動執行。`daily` 可以指定日期、強制重做、關閉 Email 或 LLM。

## Agent 角色

每個交易日，每檔進入辯論的股票會經過：技術 / 基本面 / 新聞分析師 → 多方 / 空方 → 研究主管（Claude）→ 風控；整個組合再由 CIO 決定。另外有四個可在 `config/llm.yaml` 的 `agents:` 開關的角色：

| 角色 | 做什麼 | 對交易的影響 |
|---|---|---|
| `macro` 總經分析師 | 讀市場廣度、產業輪動、VIX、10 年期殖利率，判斷風險偏好或趨避；結論提供給每位研究主管和 CIO | 會影響 |
| `second_opinion` 二審 | 另一個模型家族（OpenAI）獨立重做研究主管的判斷。意見相反 → 改為觀望；部分分歧 → 信心降一級、部位上限 5% | 會影響 |
| `portfolio_review` 風險委員會 | 先用程式算組合的產業權重、集中度、Beta、平均相關性、估計波動；積極 / 保守 / 中立三位委員提出意見；CIO 修訂定稿。完整內容在 `reports/<日期>/portfolio_review.md` | 會影響 |
| `personas` 大師評審團 | 巴菲特、林區、德魯肯米勒、貝瑞四個框架各給買進 / 觀望 / 避開 | **不影響**，只作影子紀錄 |

影子紀錄的意思是：評審團的看法照樣寫進 `memory/predictions.csv`（`source=panel`），到期後和研究主管一樣對 SPY 打分，報告的「預測檢驗」會分開列出命中率。累積幾週後，若它明顯優於研究主管，再決定要不要讓它參與決策。

選用角色失敗不會拖垮主流程：它們只試一次、逾時 60 秒，連續失敗 3 次當天就停用；必要角色則要連續兩次失敗才會換下一個 LLM 來源。

**費用**（2026-10-16 實測，10 檔）：93 次呼叫約 $0.48。其中研究主管（Claude）占三分之一；二審、評審團、總經合計不到 $0.03；風險委員會觸發時約 $0.04。

## LLM 退回鏈

1. **Kaggle Model Proxy**：每次執行時用 `kaggle benchmarks auth` 取得 1 小時效期的金鑰。實測 10 檔辯論 + CIO ≈ $0.46。
2. **Gemini API**：有設 `GEMINI_API_KEY` 才會用。
3. **Kaggle GPU kernel**：前兩層都不能用時，把整個 LLM 階段打包成 kernel（Ollama + `qwen2.5:7b`），先用 P100、再用 T4 跑完取回結果（實測 P100 約 5 分鐘）。排隊超過 20 分鐘還沒開始就刪掉，換下一個選項；T4 的隊伍在週末曾經卡住 2 小時以上。本地 7B 模型的判斷品質明顯較差，報告的「LLM 用量」會標示後端。
4. **Colab 免費 T4**：同上，透過 `google-colab-cli`。
5. 全部失敗：只發布量化結果，AI 基金當天不調倉。

每次執行的上限在 `config/llm.yaml` 的 `daily_budget_usd`（預設 $3）。

## 設定 Colab 退路（選用）

Colab CLI 的登入資訊存在 WSL 裡（見 `colab-cli-gpu` 技能，免費帳號用 `colabw_free.sh`）。登入後在 PowerShell 執行：

```powershell
wsl -d Ubuntu-24.04 -- bash -c "tar czf - -C ~/colab-free .colab-cli-oauth-config.json .config/colab-cli | base64 -w0" > colab_cli_config.txt
```

把 `colab_cli_config.txt` 的內容貼到 `COLAB_CLI_CONFIG` secret，**然後刪除這個檔案**。裡面是 Google 帳號的 OAuth refresh token，不要 commit 或分享。

注意：Colab 免費層以互動使用為優先，自動化工作可能被中斷，所以它只是最後退路。

## 本機執行

```bash
pip install -e .
python -m rags2riches daily --date 2026-10-16 --no-email      # 會改動 fund/、memory/、reports/
python -m rags2riches daily --no-llm --no-email                # 不呼叫 LLM
python -m rags2riches factor-mine --no-email
python -m rags2riches ml-push
```

本機測試請在 repo 的複本裡跑，避免把測試結果混進正式的紙上基金紀錄。

## 手動介入

- **新增待辦**：編輯 `memory/todo.yaml`，加上 `due` 和 `task`；CIO 會在到期當天處理。
- **新增觀察**：編輯 `memory/watchlist.yaml`，加上 `ticker`、`reason`、`triggers`。
- **調整策略**：`config/strategy.yaml`（因子權重、ML 權重）、`config/fund.yaml`（基金規則）、`config/llm.yaml`（模型、預算、辯論檔數）。改動基金規則時請在 commit 訊息說明，因為它會影響績效紀錄。
- **移除挖到的因子**：刪除 `config/factor_pool.yaml` 裡的項目。
