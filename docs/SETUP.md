# 設定與操作手冊

## GitHub Secrets

repo → **Settings → Secrets and variables → Actions → New repository secret**

| Secret | 必要 | 用途 |
|---|---|---|
| `KAGGLE_USERNAME`、`KAGGLE_KEY` | ✅ | Kaggle Model Proxy（LLM）、ML kernel、GPU 退路。值在 `~/.kaggle/kaggle.json` |
| `SMTP_USERNAME`、`SMTP_PASSWORD`、`MAIL_TO` | ✅ | Email。密碼用 Gmail 應用程式密碼 |
| `GEMINI_API_KEY` | 選用 | LLM 退回鏈第 2 層（Google AI Studio 免費 key） |
| `FINNHUB_API_KEY` | 選用 | 個股新聞來源（沒有時改用 Google News RSS） |
| `COLAB_CLI_CONFIG` | 選用 | LLM 退回鏈最後一層：免費 Colab T4（見下方） |

## 排程

| Workflow | 時間（UTC） | 台灣時間 | 內容 |
|---|---|---|---|
| `daily` | 週一至週五 22:30 | 週二至週六早上 06:30 | 分析剛收盤的美股交易日（台灣時間的前一天），更新基金、記憶、報告，寄 Email |
| `weekly` | 週六 06:00 | 下午 14:00 | 推送 Kaggle ML kernel（LightGBM + Kronos）、LLM 因子挖掘 |

兩個都能在 **Actions → 選 workflow → Run workflow** 手動執行。`daily` 可以指定日期、強制重做、關閉 Email 或 LLM。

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
