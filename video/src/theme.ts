import type { Speaker } from "./schema";

export const W = 1920;
export const H = 1080;
export const FPS = 30;

export const C = {
  bg: "#0D1520",
  bg2: "#142033",
  panel: "#1A2A40",
  panelHi: "#22364F",
  line: "#2D4361",
  text: "#F1F5FA",
  muted: "#93A6BC",
  gold: "#F5B942",
  up: "#3DDC97",
  down: "#FF6B6B",
  flat: "#7AA2F7",
  purple: "#C792EA",
};

export const FONT =
  '"Noto Sans CJK TC", "Noto Sans TC", "Microsoft JhengHei", "PingFang TC", "Segoe UI", sans-serif';

export const SPEAKERS: Record<Speaker, { label: string; color: string; glyph: string }> = {
  host: { label: "主持人", color: C.gold, glyph: "主" },
  bull: { label: "多方研究員", color: C.up, glyph: "多" },
  bear: { label: "空方研究員", color: C.down, glyph: "空" },
  manager: { label: "研究主管", color: C.purple, glyph: "管" },
  cio: { label: "投資長 CIO", color: C.gold, glyph: "CIO" },
};

export const RATING: Record<string, { label: string; color: string; arrow: string }> = {
  buy: { label: "買進", color: C.up, arrow: "▲" },
  hold: { label: "持有觀望", color: C.flat, arrow: "■" },
  sell: { label: "賣出", color: C.down, arrow: "▼" },
  avoid: { label: "避開", color: C.down, arrow: "▼" },
};

export const AGREE: Record<string, string> = { agree: "二審一致", partial: "二審部分分歧", conflict: "二審意見相反" };

export const pct = (x: number | null | undefined, signed = false, digits = 1) =>
  x == null ? "—" : `${signed && x > 0 ? "+" : ""}${(x * 100).toFixed(digits)}%`;
export const money = (x: number | null | undefined) => (x == null ? "—" : Math.round(x).toLocaleString("en-US"));

export const SECTOR_ZH: Record<string, string> = {
  "Information Technology": "資訊科技", "Health Care": "醫療保健", Financials: "金融", "Consumer Discretionary": "非必需消費",
  "Communication Services": "通訊服務", Industrials: "工業", "Consumer Staples": "必需消費", Energy: "能源",
  Utilities: "公用事業", "Real Estate": "不動產", Materials: "原物料",
};
