import React from "react";
import { AbsoluteFill, interpolate, spring, useCurrentFrame, useVideoConfig } from "remotion";
import type { Line, Scene } from "../schema";
import { activeLine, SCENE_PAD_IN, SCENE_PAD_OUT, type SceneTime } from "../timeline";
import { C, FONT, SPEAKERS } from "../theme";

export const Backdrop: React.FC = () => {
  const frame = useCurrentFrame();
  const drift = Math.sin(frame / 160) * 40;
  return (
    <AbsoluteFill style={{ background: `linear-gradient(160deg, ${C.bg} 0%, ${C.bg2} 100%)` }}>
      <div
        style={{
          position: "absolute", width: 900, height: 900, left: -200 + drift, top: -300, borderRadius: "50%",
          background: "radial-gradient(circle, rgba(245,185,66,0.10), rgba(245,185,66,0) 65%)",
        }}
      />
      <div
        style={{
          position: "absolute", width: 1000, height: 1000, right: -300 - drift, bottom: -400, borderRadius: "50%",
          background: "radial-gradient(circle, rgba(122,162,247,0.12), rgba(122,162,247,0) 65%)",
        }}
      />
    </AbsoluteFill>
  );
};

/** Fades a scene in and out; nothing important lives in the first/last half second. */
export const SceneFrame: React.FC<{ frames: number; children: React.ReactNode }> = ({ frames, children }) => {
  const frame = useCurrentFrame();
  const opacity = interpolate(frame, [0, 12, frames - 12, frames], [0, 1, 1, 0], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
  return (
    <AbsoluteFill style={{ fontFamily: FONT, color: C.text, opacity }}>
      <Backdrop />
      {children}
    </AbsoluteFill>
  );
};

/** What is being said, and which cues have already been spoken. */
export const useSceneState = (t: SceneTime) => {
  const frame = useCurrentFrame();
  const idx = activeLine(t.lines, frame);
  const line: Line | null = idx >= 0 ? t.scene.lines[idx] : null;
  const seen = new Set<string>();
  t.scene.lines.forEach((l, i) => {
    if (l.cue && frame >= t.lines[i].start) seen.add(l.cue);
  });
  const since = (cue: string): number => {
    const i = t.scene.lines.findIndex((l) => l.cue === cue);
    return i < 0 ? -1 : frame - t.lines[i].start;
  };
  /** frames since line `i` (clamped to the last line) started; negative before it */
  const sinceLine = (i: number): number => frame - t.lines[Math.min(i, t.lines.length - 1)].start;
  return { frame, idx, line, cue: line?.cue ?? null, seen, since, sinceLine };
};

/** Springs in once `since` (frames since the cue started) is >= 0. */
export const usePop = (since: number, delay = 0) => {
  const { fps } = useVideoConfig();
  if (since < 0) return { opacity: 0, scale: 0.92, y: 24 };
  const s = spring({ frame: since - delay, fps, config: { damping: 200 } });
  return { opacity: Math.min(1, Math.max(0, s)), scale: 0.92 + 0.08 * s, y: 24 * (1 - s) };
};

/** Break a subtitle into pages of at most `max` characters, preferring clause boundaries. */
export const paginate = (text: string, max = 34): string[] => {
  const parts = text.split(/(?<=[，。！？；：、])/).filter(Boolean);
  const pages: string[] = [];
  let cur = "";
  for (const part of parts) {
    if (cur && (cur + part).length > max) {
      pages.push(cur);
      cur = "";
    }
    cur += part;
    while (cur.length > max * 1.5) {
      pages.push(cur.slice(0, max));
      cur = cur.slice(max);
    }
  }
  if (cur) pages.push(cur);
  return pages.map((p) => p.replace(/[，、；]$/, ""));
};

export const Subtitles: React.FC<{ t: SceneTime }> = ({ t }) => {
  const { frame, idx, line } = useSceneState(t);
  if (!line) return null;
  const lt = t.lines[idx];
  const sp = SPEAKERS[line.speaker];
  const local = frame - lt.start;
  const pages = paginate(line.subtitle);
  // each page is on screen in proportion to its length, over the time the line is spoken
  const total = pages.reduce((a, p) => a + p.length, 0);
  let acc = 0, page = pages.length - 1, pageStart = 0;
  for (let i = 0; i < pages.length; i++) {
    const end = acc + pages[i].length;
    if (local < (end / total) * lt.frames) {
      page = i;
      pageStart = (acc / total) * lt.frames;
      break;
    }
    acc = end;
  }
  const opacity = interpolate(local - pageStart, [0, 5], [0, 1], { extrapolateRight: "clamp" });
  return (
    <div style={{ position: "absolute", left: 0, right: 0, bottom: 44, display: "flex", justifyContent: "center", opacity }}>
      <div
        style={{
          maxWidth: 1600, minWidth: 700, display: "flex", alignItems: "center", gap: 22, padding: "14px 34px",
          background: "rgba(8,13,20,0.86)", borderRadius: 22, border: `2px solid ${sp.color}55`,
        }}
      >
        <div style={{ color: sp.color, fontSize: 28, fontWeight: 700, whiteSpace: "nowrap" }}>{sp.label}</div>
        <div style={{ fontSize: 42, lineHeight: 1.35, fontWeight: 500 }}>{pages[page]}</div>
      </div>
    </div>
  );
};

export const Chip: React.FC<{ label: string; color: string; size?: number; solid?: boolean }> = ({
  label, color, size = 30, solid = false,
}) => (
  <div
    style={{
      display: "inline-flex", alignItems: "center", padding: `${size * 0.2}px ${size * 0.55}px`, borderRadius: 999,
      fontSize: size, fontWeight: 700, whiteSpace: "nowrap",
      background: solid ? color : `${color}26`, color: solid ? C.bg : color, border: `2px solid ${color}`,
    }}
  >
    {label}
  </div>
);

export const Panel: React.FC<{ style?: React.CSSProperties; children: React.ReactNode }> = ({ style, children }) => (
  <div style={{ background: C.panel, border: `2px solid ${C.line}`, borderRadius: 28, padding: 28, overflow: "hidden", ...style }}>
    {children}
  </div>
);

export const Header: React.FC<{ chapter: string; title: string; right?: React.ReactNode }> = ({ chapter, title, right }) => (
  <div style={{ position: "absolute", left: 80, right: 80, top: 52, display: "flex", alignItems: "center", gap: 28 }}>
    <div style={{ color: C.gold, fontSize: 30, fontWeight: 700, letterSpacing: 2, whiteSpace: "nowrap" }}>{chapter}</div>
    <div
      style={{
        fontSize: title.length > 26 ? 44 : title.length > 16 ? 54 : 66, fontWeight: 800, lineHeight: 1.15,
        whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis", minWidth: 0, maxWidth: 1250,
      }}
    >
      {title}
    </div>
    <div style={{ flex: 1 }} />
    {right}
  </div>
);

export type SceneProps = { t: SceneTime };
export const sceneFrames = (t: SceneTime) => t.frames - SCENE_PAD_IN - SCENE_PAD_OUT;
export type { Scene };
