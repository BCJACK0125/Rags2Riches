import type { Speaker } from "./schema";

export const W = 1920;
export const H = 1080;
export const FPS = 30;
/** outer margin; the picture lives between MX and W - MX, from TOP to BOTTOM (subtitles are below) */
export const MX = 120;
export const CW = W - MX * 2;
export const TOP = 300;
export const BOTTOM = 880;

// Same palette as the website (web/index.html). Rising prices are red and falling ones green, as in Taiwan;
// direction is always shown with a sign or an arrow too.
export const C = {
  bg: "#0A0F1A",
  bg2: "#111A2B",
  line: "#2A3750",
  text: "#EEF2F8",
  muted: "#93A2BC",
  gold: "#F4B73B",
  up: "#FF6B6B",
  down: "#39C98A",
  flat: "#7AA2FF",
  purple: "#B393FF",
};

export const SANS =
  '"Noto Sans CJK TC", "Noto Sans TC", "Microsoft JhengHei", "PingFang TC", sans-serif';
export const SERIF =
  '"Noto Serif CJK TC", "Noto Serif TC", "Noto Sans CJK TC", serif';

export const SPEAKERS: Record<Speaker, { label: string; color: string }> = {
  host: { label: "主持人", color: C.gold },
  bull: { label: "多方", color: C.up },
  bear: { label: "空方", color: C.down },
  manager: { label: "研究主管", color: C.purple },
  cio: { label: "投資長", color: C.gold },
};

export const RATING: Record<string, { label: string; color: string }> = {
  buy: { label: "買進", color: C.up },
  hold: { label: "觀望", color: C.gold },
  sell: { label: "賣出", color: C.down },
  avoid: { label: "避開", color: C.down },
};

export const AGREE: Record<string, string> = { agree: "二審同意", partial: "二審部分分歧", conflict: "二審意見相反" };

type Num = number | null | undefined;
export const pct = (x: Num, signed = false, digits = 1) =>
  x == null ? "—" : `${signed && x > 0 ? "+" : ""}${(x * 100).toFixed(digits).replace(/^-(0\.?0*)$/, "$1").replace("-", "−")}%`;
export const money = (x: Num) => (x == null ? "—" : Math.round(x).toLocaleString("en-US"));
export const tone = (x: Num) => (x == null || x === 0 ? C.muted : x > 0 ? C.up : C.down);
export const md = (day: string) => `${Number(day.slice(5, 7))}/${Number(day.slice(8, 10))}`;
