import React from "react";
import { AbsoluteFill, useCurrentFrame } from "remotion";
import { Split } from "../components/charts";
import { fit, Label, ramp, Rise, Subtitles, useBeats, type SceneProps } from "../components/ui";
import type { Storyboard } from "../schema";
import { C, CW, md, MX, pct, RATING, SANS, SERIF, tone } from "../theme";

/** A long headline goes on two lines, broken at a comma when it has one. */
const twoLines = (text: string): string[] => {
  if (text.length <= 12) return [text];
  const at = text.search(/[，：]/);
  if (at >= 3 && at <= text.length - 3) return [text.slice(0, at + 1), text.slice(at + 1)];
  // no comma: split near the middle, but not inside a number or an English word
  let cut = Math.ceil(text.length / 2);
  while (cut < text.length - 2 && /[A-Za-z0-9.%]/.test(text[cut]) && /[A-Za-z0-9.% ]/.test(text[cut - 1])) cut++;
  return text.length > 14 ? [text.slice(0, cut), text.slice(cut)] : [text];
};

const Big: React.FC<{ text: string; size: number; since: number; width?: number }> = ({ text, size, since, width = CW }) => {
  const rows = twoLines(text);
  const px = Math.min(...rows.map((r) => fit(r, size, width)));
  return (
    <div style={{ fontFamily: SERIF, fontWeight: 700, fontSize: px, lineHeight: 1.28 }}>
      {rows.map((r, i) => (
        <div key={r} style={{ overflow: "hidden", whiteSpace: "nowrap" }}>
          <div style={{ translate: `0px ${(1 - ramp(since, i * 6, 28)) * 110}%` }}>{r}</div>
        </div>
      ))}
    </div>
  );
};

export const OpenScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { frame, since } = useBeats(t);
  const n = since("numbers"), a = since("agenda");
  const invested = v.from + (v.to - v.from) * ramp(n, 10, 40);
  return (
    <>
      <div style={{ position: "absolute", left: MX, top: 190 }}><Big text={t.scene.headline} size={148} since={frame} /></div>
      <Rise since={n} style={{ position: "absolute", left: MX, top: 640, width: 960 }}>
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", marginBottom: 16 }}>
          <div style={{ fontSize: 44, fontWeight: 700 }}>持股 {pct(invested, false, 0)}</div>
          <Label>{Math.abs(v.to - v.from) > 0.005 ? `調整前 ${pct(v.from, false, 0)}　` : ""}現金 {pct(1 - invested, false, 0)}</Label>
        </div>
        <Split value={invested} width={960} height={26} ghost={v.from} />
        <div style={{ marginTop: 20 }}>
          <Label>成立以來 <span style={{ color: tone(v.total_return), fontWeight: 700 }}>{pct(v.total_return, true)}</span>
            {v.excess != null && <>　{v.excess >= 0 ? "領先" : "落後"} SPY {pct(Math.abs(v.excess))}</>}</Label>
        </div>
      </Rise>
      <Rise since={a} style={{ position: "absolute", left: 1220, top: 630, width: 580 }}>
        <Label color={C.gold}>今天的焦點辯論</Label>
        {(v.focus ?? []).map((f: { ticker: string; name: string; rating: string }) => (
          <div key={f.ticker} style={{ display: "flex", alignItems: "baseline", gap: 20, marginTop: 14, whiteSpace: "nowrap" }}>
            <div style={{ fontSize: fit(f.name, 46, 400), fontWeight: 700 }}>{f.name}</div>
            <Label>{f.ticker}</Label>
          </div>
        ))}
      </Rise>
      <Subtitles t={t} />
    </>
  );
};

export const OutroScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { frame } = useBeats(t);
  return (
    <>
      <div style={{ position: "absolute", left: MX, top: 250 }}>
        <Label color={C.gold}>今天記住這一句</Label>
        <div style={{ height: 16 }} />
        <Big text={t.scene.headline} size={110} since={frame} />
      </div>
      <Rise since={frame} delay={14} style={{ position: "absolute", left: MX, top: 660, width: CW, borderTop: `2px solid ${C.line}`, paddingTop: 30 }}>
        {v.next && <div style={{ fontSize: 38, marginBottom: 18 }}><span style={{ color: C.gold }}>下一個日期</span>　{v.next}</div>}
        <Label>{v.disclaimer}</Label>
      </Rise>
      <Subtitles t={t} />
    </>
  );
};

/** YouTube thumbnail: readable at the size of a phone list. */
export const Thumbnail: React.FC<{ storyboard: Storyboard }> = ({ storyboard }) => {
  useCurrentFrame();
  const v = storyboard.scenes.find((s) => s.type === "open")?.visual ?? {};
  const focus = v.focus ?? [];
  return (
    <AbsoluteFill style={{ background: `linear-gradient(150deg, ${C.bg2}, ${C.bg})`, color: C.text, fontFamily: SANS, padding: "70px 100px" }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 54, fontWeight: 700, color: C.gold }}>
        <span>AI 美股研究</span><span>{md(storyboard.date)}</span>
      </div>
      <div style={{ marginTop: 60, height: 520, display: "flex", alignItems: "center" }}><Big text={storyboard.headline} size={230} since={99} width={1720} /></div>
      <div style={{ position: "absolute", left: 100, bottom: 80, display: "flex", gap: 50, fontSize: 72, fontWeight: 700 }}>
        {focus.map((f: { ticker: string; rating: string }) => (
          <span key={f.ticker}>{f.ticker} <span style={{ color: RATING[f.rating]?.color }}>{RATING[f.rating]?.label}</span></span>
        ))}
      </div>
      <div style={{ position: "absolute", left: 0, right: 0, bottom: 0 }}><Split value={v.to ?? 0} width={1920} height={24} /></div>
    </AbsoluteFill>
  );
};
