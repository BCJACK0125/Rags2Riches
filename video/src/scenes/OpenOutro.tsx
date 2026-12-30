import React from "react";
import { AbsoluteFill } from "remotion";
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

type Tile = { ticker: string; series: number[]; word: string; color: string };

/** What the fund does with the stock; only when it does nothing, the research rating. A stock that is sold never reads "買進". */
const verdict = (v: { rating: string; weight?: { from: number; to: number } }): { word: string; color: string } => {
  const from = v.weight?.from ?? 0, to = v.weight?.to ?? 0;
  if (to < 0.0005 && from >= 0.0005) return { word: "全數賣出", color: C.down };
  if (to - from >= 0.005) return { word: from < 0.0005 ? "新買進" : "加碼", color: C.up };
  if (from - to >= 0.005) return { word: "減碼", color: C.down };
  const r = RATING[v.rating];
  return { word: r ? `評等 ${r.label}` : "", color: r?.color ?? C.gold };
};

const Spark: React.FC<{ values: number[]; color: string; width: number; height: number; id: string }> = ({ values, color, width, height, id }) => {
  if (values.length < 2) return null;
  const lo = Math.min(...values), span = Math.max(...values) - lo || 1, pad = 14;
  const pts = values.map((v, i) => [(i / (values.length - 1)) * (width - pad), pad + (1 - (v - lo) / span) * (height - pad * 2)]);
  const d = pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)} ${y.toFixed(1)}`).join("");
  const [ex, ey] = pts[pts.length - 1];
  return (
    <svg width={width} height={height}>
      <defs><linearGradient id={id} x1="0" y1="0" x2="0" y2="1"><stop offset="0" stopColor={color} stopOpacity={0.38} /><stop offset="1" stopColor={color} stopOpacity={0} /></linearGradient></defs>
      <path d={`${d}L${ex} ${height}L0 ${height}Z`} fill={`url(#${id})`} />
      <path d={d} fill="none" stroke={color} strokeWidth={8} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={ex} cy={ey} r={13} fill={color} />
    </svg>
  );
};

/** YouTube thumbnail: the headline and the stocks of the day, readable at the size of a phone list.
 *  YouTube puts the video length over the bottom right corner, so only the end of a chart is there. */
export const Thumbnail: React.FC<{ storyboard: Storyboard }> = ({ storyboard }) => {
  const of = (type: string) => storyboard.scenes.filter((s) => s.type === type).map((s) => s.visual);
  const open = of("open")[0] ?? {};
  const tiles: Tile[] = of("debate").slice(0, 2).map((v) => ({ ticker: v.ticker, series: v.series ?? [], ...verdict(v) }));
  if (!tiles.length) tiles.push({ ticker: "SPY", series: of("market")[0]?.spy ?? [], word: `持股 ${pct(open.to ?? 0, false, 0)}`, color: C.gold });
  const rows = twoLines(storyboard.headline).map((r) => r.replace(/[，：]$/, ""));
  const size = Math.min(...rows.map((r) => fit(r, 216, 1740)));
  const gap = 40, width = (1740 - gap * (tiles.length - 1)) / tiles.length;
  return (
    <AbsoluteFill style={{ background: `radial-gradient(circle at 85% 0%, #22365C, ${C.bg2} 45%, ${C.bg})`, color: C.text, fontFamily: SANS }}>
      <div style={{ position: "absolute", left: 0, top: 0, bottom: 0, width: 22, background: C.gold }} />
      <div style={{ position: "absolute", left: 90, right: 90, top: 56, display: "flex", justifyContent: "space-between", alignItems: "center", fontWeight: 700 }}>
        <span style={{ fontSize: 50, background: C.gold, color: C.bg, borderRadius: 14, padding: "6px 28px" }}>AI 美股研究日報</span>
        <span style={{ fontSize: 84, lineHeight: 1 }}>{md(storyboard.date)}</span>
      </div>
      <div style={{ position: "absolute", left: 90, top: 170, height: 520, display: "flex", flexDirection: "column", justifyContent: "center", fontWeight: 900, fontSize: size, lineHeight: 1.18, whiteSpace: "nowrap" }}>
        {rows.map((r, i) => <div key={r} style={{ color: i === rows.length - 1 && i > 0 ? C.gold : C.text }}>{r}</div>)}
      </div>
      <div style={{ position: "absolute", left: 90, bottom: 56, display: "flex", gap }}>
        {tiles.map((x) => (
          <div key={x.ticker} style={{ position: "relative", width, height: 300, borderRadius: 26, background: "rgba(255,255,255,0.06)", border: `3px solid ${C.line}`, overflow: "hidden", boxSizing: "border-box" }}>
            <div style={{ position: "absolute", right: 0, bottom: 0 }}><Spark id={`g-${x.ticker}`} values={x.series} color={C.flat} width={width - 440} height={250} /></div>
            <div style={{ position: "absolute", left: 40, top: 26, fontSize: 116, fontWeight: 900, lineHeight: 1.15 }}>{x.ticker}</div>
            {x.word && <div style={{ position: "absolute", left: 40, bottom: 32, fontSize: 62, fontWeight: 900, lineHeight: 1.2, color: C.bg, background: x.color, borderRadius: 14, padding: "6px 26px", whiteSpace: "nowrap" }}>{x.word}</div>}
          </div>
        ))}
      </div>
    </AbsoluteFill>
  );
};
