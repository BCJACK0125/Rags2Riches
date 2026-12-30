import React from "react";
import { AbsoluteFill, Easing, interpolate, useCurrentFrame } from "remotion";
import type { Line } from "../schema";
import { activeLine, type SceneTime } from "../timeline";
import { BOTTOM, C, CW, MX, SANS, SERIF, SPEAKERS, TOP } from "../theme";

export const EASE = Easing.bezier(0.16, 1, 0.3, 1);
const CLAMP = { extrapolateLeft: "clamp", extrapolateRight: "clamp" } as const;

/** 0 → 1 over `dur` frames once `since` passes `delay`. */
export const ramp = (since: number, delay = 0, dur = 22) =>
  interpolate(since - delay, [0, dur], [0, 1], { ...CLAMP, easing: EASE });

/** What is being said, and how long ago each part of the scene was first mentioned. */
export const useBeats = (t: SceneTime) => {
  const frame = useCurrentFrame();
  const idx = activeLine(t.lines, frame);
  const line: Line | null = idx >= 0 ? t.scene.lines[idx] : null;
  /** frames since the first line with this cue started; negative before it, and when there is no such line */
  const since = (cue: string): number => {
    const i = t.scene.lines.findIndex((l) => l.cue === cue);
    return i < 0 ? -9999 : frame - t.lines[i].start;
  };
  /** lines of this cue that have started, with their age */
  const said = (cue: string) =>
    t.scene.lines.map((l, i) => ({ text: l.text, cue: l.cue, since: frame - t.lines[i].start })).filter((l) => l.cue === cue && l.since >= 0);
  return { frame, idx, line, cue: line?.cue ?? null, since, said };
};

/** One continuous background for the whole video, so cuts never dip to black. */
export const Backdrop: React.FC = () => {
  const frame = useCurrentFrame();
  const a = Math.sin(frame / 220) * 60;
  return (
    <AbsoluteFill style={{ background: `linear-gradient(165deg, ${C.bg2} 0%, ${C.bg} 55%)` }}>
      <div style={{ position: "absolute", width: 1500, height: 1100, left: 700 + a, top: -640, borderRadius: "50%",
        background: "radial-gradient(closest-side, rgba(244,183,59,0.13), rgba(244,183,59,0))" }} />
      <div style={{ position: "absolute", width: 1400, height: 1000, left: -560 - a, top: 520, borderRadius: "50%",
        background: "radial-gradient(closest-side, rgba(122,162,255,0.10), rgba(122,162,255,0))" }} />
    </AbsoluteFill>
  );
};

/** Brand, date and one segment per chapter; the running segment fills up. */
export const TopBar: React.FC<{ date: string; scenes: SceneTime[] }> = ({ date, scenes }) => {
  const frame = useCurrentFrame();
  const gap = 8;
  const total = scenes.reduce((a, s) => a + s.frames, 0);
  const room = CW - gap * (scenes.length - 1);
  return (
    <div style={{ position: "absolute", left: MX, top: 46, width: CW, fontFamily: SANS }}>
      <div style={{ display: "flex", gap }}>
        {scenes.map((s) => (
          <div key={s.scene.id} style={{ width: (s.frames / total) * room, height: 4, borderRadius: 2, background: C.line, overflow: "hidden" }}>
            <div style={{ height: "100%", background: C.gold, width: `${interpolate(frame, [s.start, s.start + s.frames], [0, 100], CLAMP)}%` }} />
          </div>
        ))}
      </div>
      <div style={{ display: "flex", justifyContent: "space-between", marginTop: 16, fontSize: 24, color: C.muted }}>
        <span style={{ letterSpacing: 3 }}>RAGS2RICHES　AI 美股研究日報</span>
        <span style={{ fontVariantNumeric: "tabular-nums" }}>{date.replace(/-/g, ".")}</span>
      </div>
    </div>
  );
};

const fit = (text: string, size: number, width: number) => {
  // full-width characters count 1, latin letters and digits a bit more than half
  const units = [...text].reduce((a, ch) => a + (/[ -~]/.test(ch) ? 0.58 : 1), 0);
  return Math.min(size, Math.floor(width / Math.max(1, units)));
};
export { fit };

/** Chapter name and the conclusion of the scene. */
export const Headline: React.FC<{ chapter: string; text: string; right?: React.ReactNode }> = ({ chapter, text, right }) => {
  const frame = useCurrentFrame();
  const a = ramp(frame, 0, 18), b = ramp(frame, 4, 24);
  return (
    <>
      <div style={{ position: "absolute", left: MX, top: 134, fontSize: 28, fontWeight: 600, color: C.gold, letterSpacing: 2, opacity: a }}>{chapter}</div>
      <div style={{ position: "absolute", left: MX, top: 172, height: 100, overflow: "hidden", display: "flex", alignItems: "center" }}>
        <div style={{ fontFamily: SERIF, fontWeight: 700, whiteSpace: "nowrap", lineHeight: 1.3, fontSize: fit(text, 70, right ? CW - 420 : CW),
          translate: `0px ${(1 - b) * 70}px`, opacity: b }}>
          {text}
        </div>
      </div>
      {right && <div style={{ position: "absolute", right: MX, top: 172, height: 100, display: "flex", alignItems: "center" }}>{right}</div>}
    </>
  );
};

/** The area between headline and subtitles. */
export const Stage: React.FC<{ children: React.ReactNode; opacity?: number; style?: React.CSSProperties }> = ({ children, opacity = 1, style }) => (
  <div style={{ position: "absolute", left: MX, top: TOP, width: CW, height: BOTTOM - TOP, opacity, ...style }}>{children}</div>
);

/** Rises into place `delay` frames after `since` reaches zero. */
export const Rise: React.FC<{ since: number; delay?: number; style?: React.CSSProperties; children: React.ReactNode }> = ({ since, delay = 0, style, children }) => {
  const s = ramp(since, delay);
  return <div style={{ ...style, opacity: s, translate: `0px ${(1 - s) * 26}px` }}>{children}</div>;
};

export const Label: React.FC<{ children: React.ReactNode; color?: string; size?: number }> = ({ children, color = C.muted, size = 28 }) => (
  <div style={{ fontSize: size, color, lineHeight: 1.4, whiteSpace: "nowrap" }}>{children}</div>
);

/** A number that matters, with what it means under it. */
export const Figure: React.FC<{ label: string; value: string; note?: string; color?: string; size?: number }> = ({ label, value, note, color = C.text, size = 92 }) => (
  <div>
    <Label>{label}</Label>
    <div style={{ fontSize: size, fontWeight: 700, color, lineHeight: 1.18, whiteSpace: "nowrap", fontVariantNumeric: "tabular-nums" }}>{value}</div>
    {note && <Label size={26}>{note}</Label>}
  </div>
);

/** Percentages, prices and multiples in a sentence (not years or day counts) get the accent colour, so the evidence stands out. */
export const Emph: React.FC<{ text: string; color: string }> = ({ text, color }) => (
  <>
    {text.split(/([+\-−]?\d[\d,]*(?:\.\d+)?\s?(?:%|倍|元|億美元|億|萬)|[+\-−]?\d+\.\d+)/).map((p, i) =>
      i % 2 ? <span key={i} style={{ color, fontWeight: 700 }}>{p}</span> : <React.Fragment key={i}>{p}</React.Fragment>,
    )}
  </>
);

/** Break a subtitle into pages of at most `max` characters, preferring clause boundaries. */
export const paginate = (text: string, max = 30): string[] => {
  const pages: string[] = [];
  let cur = "";
  for (const part of text.split(/(?<=[，。！？；：])/).filter(Boolean)) {
    if (cur && (cur + part).length > max) {
      pages.push(cur);
      cur = "";
    }
    cur += part;
    while (cur.length > max * 1.4) {
      // never cut inside a number or an English word
      let cut = max;
      while (cut > max / 2 && /[A-Za-z0-9.%]/.test(cur[cut]) && /[A-Za-z0-9.%]/.test(cur[cut - 1])) cut--;
      pages.push(cur.slice(0, cut));
      cur = cur.slice(cut);
    }
  }
  if (cur) pages.push(cur);
  return pages.map((p) => p.replace(/[，；。]$/, ""));
};

/** `quiet` cues are lines the picture already shows as large quotes. */
export const Subtitles: React.FC<{ t: SceneTime; quiet?: string[] }> = ({ t, quiet = [] }) => {
  const { frame, idx, line } = useBeats(t);
  if (!line || quiet.includes(line.cue ?? "")) return null;
  const lt = t.lines[idx];
  const sp = SPEAKERS[line.speaker];
  const local = frame - lt.start;
  const pages = paginate(line.subtitle);
  // each page is on screen in proportion to its length, over the time the line is spoken
  const total = pages.reduce((a, p) => a + p.length, 0);
  let acc = 0, page = pages.length - 1;
  for (let i = 0; i < pages.length; i++) {
    acc += pages[i].length;
    if (local < (acc / total) * lt.frames) {
      page = i;
      break;
    }
  }
  return (
    <div style={{ position: "absolute", left: MX, width: CW, top: 930, height: 90, display: "flex", alignItems: "center", justifyContent: "center", gap: 26 }}>
      {line.speaker !== "host" && (
        <div style={{ color: sp.color, fontSize: 28, fontWeight: 700, whiteSpace: "nowrap", borderRight: `2px solid ${sp.color}`, paddingRight: 24 }}>{sp.label}</div>
      )}
      <div style={{ fontSize: 44, fontWeight: 500, whiteSpace: "nowrap", textShadow: "0 2px 14px rgba(0,0,0,.7)" }}>{pages[page]}</div>
    </div>
  );
};

export type SceneProps = { t: SceneTime };
