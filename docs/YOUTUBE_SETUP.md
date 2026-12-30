# YouTube 自動上傳：一次性設定

做完之後，每支新影片都會自動上傳到你的頻道，不用開電腦。整個過程免費，不需要綁信用卡。

## 1. 建立 Google Cloud 專案

1. 用**擁有 YouTube 頻道的 Google 帳號**登入 [Google Cloud Console](https://console.cloud.google.com/)。還沒有頻道的話，先到 YouTube 建立一個。
2. 左上角的專案選單 →「新增專案」，名稱隨意（例如 `rags2riches`）→ 建立，並切換到這個專案。
3. 如果跳出免費試用或付款資料的畫面，略過即可。

## 2. 啟用 YouTube Data API

1. 打開 [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com)，確認上方是剛才的專案。
2. 按「啟用」。

## 3. 設定授權畫面

1. 打開 [Google Auth Platform](https://console.cloud.google.com/auth/overview) →「開始」。
2. 應用程式名稱填 `Rags2Riches`，支援電子郵件和聯絡資訊填你自己的信箱；目標對象選「外部」。
3. 到左側「品牌」，填完後按「儲存」（不要上傳標誌，否則需要送審）：
   - 應用程式首頁：`https://bcjack0125.github.io/Rags2Riches/`
   - 隱私權政策連結：`https://bcjack0125.github.io/Rags2Riches/privacy.html`
   - 授權網域：`bcjack0125.github.io`
4. 完成後到左側「目標對象」，按「**發布應用程式**」，讓狀態變成「**實際運作中**」（In production）。

> 這一步很重要：停在「測試中」（Testing）的話，授權 7 天後就會失效，影片會停止上傳。只有你自己使用，不需要送 Google 審核。

## 4. 建立用戶端

1. 左側「用戶端」→「建立用戶端」。
2. 應用程式類型選「**電腦版應用程式**」，名稱隨意 → 建立。
3. 按「下載 JSON」，存到「下載」資料夾。**不要**放進 repo，也不要傳給任何人。

## 5. 授權（在自己的電腦執行）

需要先登入過 GitHub CLI（`gh auth status` 顯示已登入）。在 Rags2Riches 資料夾開啟 PowerShell：

```powershell
pip install -e .
python -m rags2riches.video.youtube_auth "$HOME\Downloads\client_secret_你的檔名.json"
```

1. 瀏覽器會打開 Google 頁面，選擇要上傳的頻道。
2. 看到「Google 尚未驗證這個應用程式」時，按「進階」→「前往 Rags2Riches」。這是你自己的程式。
3. 同意「管理你的 YouTube 影片」的上傳權限。

程式會把三個值直接存成 GitHub Secrets，不會顯示在畫面上：`YOUTUBE_CLIENT_ID`、`YOUTUBE_CLIENT_SECRET`、`YOUTUBE_REFRESH_TOKEN`。看到「完成」之後，就可以刪除下載的 JSON。

## 6. 測試

GitHub → **Actions → video → Run workflow**，填一個已經有影片的日期，勾選 `upload_only`。幾分鐘後影片就會出現在 [YouTube 工作室](https://studio.youtube.com/)；這個模式不會重做影片，也不會寄信。

## 設定（`config/video.yaml` 的 `youtube:`）

| 項目 | 預設 | 說明 |
|---|---|---|
| `enabled` | `true` | 設成 `false` 就停止上傳 |
| `privacy` | `unlisted` | `private` 只有你能看；`unlisted` 有連結的人能看；`public` 公開 |
| `category_id` | `27` | 27 是教育，25 是新聞與政治 |
| `synthetic_label` | `true` | 向 YouTube 申報內含 AI 合成內容 |
| `upload_without_speech` | `false` | 旁白不完整的影片不上傳 |

## 會發生什麼、不會發生什麼

- 同一天只上傳一次。影片連結記在 `reports/<日期>/video/youtube.json`；YouTube 不能替換影片內容，所以重跑時沿用舊影片。真的要再傳一次，執行時勾選 `reupload`，舊影片要自己到 YouTube 刪除。
- 上傳失敗不影響報告、GitHub Release 和 Email，原因會寫在 Email 裡。
- 這個授權只能上傳，不能讀取、修改或刪除你頻道上的其他影片。
- 縮圖每天自動產生：當天標題、焦點股票的走勢，以及基金實際的動作。自訂縮圖需要頻道先[驗證電話號碼](https://www.youtube.com/verify)；沒有驗證時，影片照常上傳，縮圖由 YouTube 自動挑選。

## 疑難排解

| Email 裡的訊息 | 處理 |
|---|---|
| 授權已失效（`invalid_grant`） | 確認第 3 步是「實際運作中」，再做一次第 5 步。超過六個月沒有使用也會失效 |
| `youtubeSignupRequired` | 這個 Google 帳號還沒有 YouTube 頻道 |
| `accessNotConfigured` | 第 2 步沒有啟用，或啟用在別的專案 |
| `quotaExceeded`、`uploadLimitExceeded` | 當天的上傳次數用完了，隔天再試 |

要取消授權：到 [Google 帳號的第三方連線](https://myaccount.google.com/connections)移除 Rags2Riches。
