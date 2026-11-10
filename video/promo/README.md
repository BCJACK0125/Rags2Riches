# 專案介紹影片

`intro.html` 是 1920×1080 的動畫頁：`seek(t)` 直接算出時間 t 的畫面，不靠 CSS 動畫，所以每一格都能重現。
`render.js` 用 Playwright 逐格截圖、交給 FFmpeg 壓成 MP4，再配上 FFmpeg 合成的背景和弦。

```bash
PYTHONPATH=src python -m rags2riches.site --out site     # 第 8 幕要用網站截圖
cd video/promo && npm install
node render.js --site ../../site --out ../out/rags2riches-intro.mp4
node render.js --site ../../site --out ../out/check.mp4 --stills 5,24,41   # 先看幾張單格
```

需要本機的 Chrome（`--chrome` 指定路徑）與 FFmpeg。字幕寫在 `intro.html` 的 `CAPTIONS`，各幕時間在 `SCENES`。
