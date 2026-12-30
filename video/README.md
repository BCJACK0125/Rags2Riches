# 每日影片的畫面（Remotion）

資料驅動：`src/rags2riches/video/storyboard.py` 產生 `storyboard.json`，這裡只負責畫面。

```console
npm ci
npm run dev                  # 預覽，使用 fixtures/storyboard.json
npm run lint
```

- `src/scenes/`：每種場景一個元件；`src/components/ui.tsx`：版面、標題、字幕、進場動畫；`src/theme.ts`：顏色與字型。
- 場景的 `headline` 是該畫面的結論；`cue` 決定旁白講到哪裡時，哪個部分出現。
- 多空辯論與委員發言的台詞本身就是主畫面，這時不另外顯示字幕。
- 漲為紅、跌為綠，和網站一致，並一律附上正負號或箭頭。
- 改動 `src/timeline.ts` 的常數時，要同步修改 `src/rags2riches/video/timeline.py`（YouTube 章節用），測試會檢查。
