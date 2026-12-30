import React from "react";
import { Split } from "../components/charts";
import { Emph, Headline, Label, ramp, Rise, Stage, Subtitles, useBeats, type SceneProps } from "../components/ui";
import { C, CW, md, pct, RATING } from "../theme";

type Row = { ticker: string; name: string; rating: string; conviction: number; held: number; fired: boolean; reason: string };

export const OthersScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { since } = useBeats(t);
  const rows: Row[] = v.rows ?? [];
  const fired = ramp(since("fired"), 0, 20);
  const half = Math.ceil(rows.length / 2);
  return (
    <>
      <Headline chapter={t.scene.chapter} text={t.scene.headline} />
      <Stage style={{ display: "flex", gap: 80 }}>
        {[rows.slice(0, half), rows.slice(half)].map((col, c) => (
          <div key={c} style={{ width: 800 }}>
            {col.map((r, i) => {
              const rt = RATING[r.rating] ?? RATING.hold;
              return (
                <Rise key={r.ticker} since={since("board")} delay={(i + c * half) * 3}
                  style={{ height: 92, borderTop: `2px solid ${C.line}`, display: "flex", alignItems: "center", gap: 22 }}>
                  <div style={{ width: 118, fontSize: 36, fontWeight: 700 }}>{r.ticker}</div>
                  <div style={{ width: 70, fontSize: 30, fontWeight: 700, color: rt.color }}>{rt.label}</div>
                  <div style={{ flex: 1, minWidth: 0, fontSize: 25, lineHeight: 1.35, color: C.muted, overflow: "hidden", maxHeight: 68 }}>{r.reason}</div>
                  <div style={{ width: 106, textAlign: "right" }}>
                    {r.fired && <div style={{ fontSize: 22, color: C.gold, opacity: 0.35 + 0.65 * fired, fontWeight: 700 }}>觸發條件</div>}
                    {r.held > 0 && <div style={{ fontSize: 24, color: C.text }}>持 {pct(r.held)}</div>}
                  </div>
                </Rise>
              );
            })}
          </div>
        ))}
      </Stage>
      <Subtitles t={t} />
    </>
  );
};

type Change = { ticker: string; from: number; to: number; side?: string; reason?: string };

/** Ticker, before → after, and a bar whose bright part is the change. */
const ChangeRow: React.FC<{ x: Change; max: number; since: number; delay: number; width: number; height: number }> = ({ x, max, since, delay, width, height }) => {
  const up = x.to > x.from;
  const color = up ? C.up : C.down;
  const barW = x.reason === undefined ? width - 640 : 430;
  const g = ramp(since, delay + 8, 30);
  const px = (w: number) => (w / max) * barW;
  const lo = Math.min(x.from, x.to), hi = Math.max(x.from, x.to);
  return (
    <Rise since={since} delay={delay} style={{ width, height, borderTop: `2px solid ${C.line}`, display: "flex", alignItems: "center", gap: 30, whiteSpace: "nowrap" }}>
      <div style={{ width: 130, fontSize: 42, fontWeight: 700 }}>{x.ticker}</div>
      <div style={{ width: 120, fontSize: 32, fontWeight: 700, color }}>{up ? "▲ 加碼" : "▼ 減碼"}</div>
      <div style={{ width: barW, height: 18, borderRadius: 9, background: `${C.line}88`, position: "relative", overflow: "hidden" }}>
        <div style={{ position: "absolute", height: "100%", width: px(lo), background: C.muted }} />
        <div style={{ position: "absolute", height: "100%", left: px(lo), width: px(hi - lo) * g, background: color }} />
      </div>
      <div style={{ width: 290, fontSize: 36, fontVariantNumeric: "tabular-nums" }}><span style={{ color: C.muted }}>{pct(x.from)} → </span><b>{pct(x.to)}</b></div>
      {x.reason !== undefined && <div style={{ flex: 1, minWidth: 0, fontSize: 28, color: C.muted, lineHeight: 1.4, whiteSpace: "normal" }}>{x.reason}</div>}
    </Rise>
  );
};

const VOICE: Record<string, string> = { aggressive: C.up, conservative: C.down, neutral: C.flat };

export const CommitteeScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { cue, since, said } = useBeats(t);
  const voices: { key: string; label: string }[] = v.voices ?? [];
  const changes: Change[] = v.changes ?? [];
  const max = Math.max(0.02, ...changes.flatMap((x) => [x.from, x.to]));
  const done = since("change");
  const d = v.diag ?? {};
  return (
    <>
      <Headline chapter={t.scene.chapter} text={t.scene.headline} />
      <Stage opacity={1 - ramp(done, -8, 10)}>
        <Rise since={since("intro")} style={{ display: "flex", gap: 70 }}>
          <Label size={32}>投資長的初稿</Label>
          <Label size={32} color={C.text}>{d.n_positions ?? "—"} 檔持股</Label>
          <Label size={32} color={C.text}>現金 {pct(d.cash, false, 0)}</Label>
          {d.weighted_beta != null && <Label size={32} color={C.text}>大盤漲 1%，組合約漲 {Number(d.weighted_beta).toFixed(2)}%</Label>}
        </Rise>
        <div style={{ display: "flex", gap: 50, marginTop: 56 }}>
          {voices.map((m) => {
            const lines = said(m.key);
            const text = lines.map((l) => l.text.replace(/^(積極派|保守派|中立派)(認為|則認為|說|則說|批評|主張)?[，：:]?\s*/, "")).join("");
            const on = cue === m.key;
            return (
              <div key={m.key} style={{ width: (CW - 50 * (voices.length - 1)) / Math.max(1, voices.length), opacity: on ? 1 : lines.length ? 0.6 : 0.25 }}>
                <div style={{ height: 6, borderRadius: 3, background: VOICE[m.key], marginBottom: 26 }} />
                <div style={{ fontSize: 36, fontWeight: 700, color: VOICE[m.key] }}>{m.label}</div>
                {lines.length > 0 && <Rise since={lines[0].since} style={{ marginTop: 20, fontSize: text.length > 60 ? 34 : 40, lineHeight: 1.5 }}><Emph text={text} color={VOICE[m.key]} /></Rise>}
              </div>
            );
          })}
        </div>
      </Stage>
      <Stage opacity={ramp(done, 0, 12)}>
        <Label size={32}>初稿 → 定稿</Label>
        <div style={{ height: 24 }} />
        {changes.slice(0, 5).map((x, i) => <ChangeRow key={x.ticker} x={x} max={max} since={done} delay={i * 6} width={CW} height={changes.length > 3 ? 92 : 130} />)}
        {!changes.length && <div style={{ fontSize: 60, fontWeight: 700, marginTop: 120 }}>聽完三方意見，維持原案</div>}
      </Stage>
      <Subtitles t={t} quiet={["aggressive", "conservative", "neutral"]} />
    </>
  );
};

export const DecisionScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { since } = useBeats(t);
  const orders: Change[] = v.orders ?? [];
  const o = since("orders"), m = since("mix");
  const max = Math.max(0.02, ...orders.flatMap((x) => [x.from, x.to]));
  const shown = orders.slice(0, 4);
  const mix: { ticker: string; weight: number }[] = (v.mix ?? []).filter((x: { weight: number }) => x.weight > 0.0005);
  return (
    <>
      <Headline chapter={t.scene.chapter} text={t.scene.headline} />
      <Stage>
        {shown.map((x, i) => <ChangeRow key={x.ticker} x={x} max={max} since={o} delay={i * 8} width={CW} height={92} />)}
        {!orders.length && <Rise since={o} style={{ fontSize: 80, fontWeight: 700, marginTop: 80 }}>明天開盤不下單</Rise>}
        {v.n_orders > shown.length && <Label>另有 {v.n_orders - shown.length} 筆較小的調整</Label>}
        <Rise since={m} style={{ position: "absolute", bottom: 0, left: 0, width: CW }}>
          <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 14 }}>
            <div style={{ fontSize: 36, fontWeight: 700, color: C.gold }}>持股 {pct(v.to, false, 0)}</div>
            <div style={{ fontSize: 36, fontWeight: 700, color: C.muted }}>現金 {pct(1 - v.to, false, 0)}</div>
          </div>
          <Split value={v.from + (v.to - v.from) * ramp(m, 10, 36)} width={CW} height={26} ghost={v.from} />
          <div style={{ marginTop: 16 }}><Label size={26}>{mix.slice(0, 9).map((x) => `${x.ticker} ${pct(x.weight)}`).join("　")}{mix.length > 9 ? `　另 ${mix.length - 9} 檔` : ""}</Label></div>
        </Rise>
      </Stage>
      <Subtitles t={t} />
    </>
  );
};

export const WatchScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { since } = useBeats(t);
  const rules: { if: string; then: string; tone: string }[] = v.rules ?? [];
  const dates: { date: string; text: string; ticker: string | null }[] = v.dates ?? [];
  const r = since("rules"), d = since("dates");
  return (
    <>
      <Headline chapter={t.scene.chapter} text={t.scene.headline} />
      <Stage>
        {rules.map((x, i) => {
          const color = x.tone === "up" ? C.up : C.down;
          return (
            <Rise key={x.if} since={r} delay={i * 14} style={{ display: "flex", alignItems: "center", minHeight: rules.length > 2 ? 96 : 124, borderTop: `2px solid ${C.line}`, gap: 34 }}>
              <div style={{ fontSize: 30, color: C.muted, width: 70 }}>如果</div>
              <div style={{ width: 820, fontSize: x.if.length > 26 ? 34 : 42, fontWeight: 600, lineHeight: 1.35 }}>{x.if}</div>
              <div style={{ fontSize: 44, color }}>{x.tone === "up" ? "▲" : "▼"}</div>
              <div style={{ flex: 1, fontSize: x.then.length > 16 ? 34 : 42, fontWeight: 700, lineHeight: 1.35, color }}>{x.then}</div>
            </Rise>
          );
        })}
        <Rise since={d} style={{ position: rules.length ? "absolute" : "static", bottom: 0, left: 0, width: CW }}>
          <Label size={30} color={C.gold}>日曆</Label>
          <div style={{ display: "flex", marginTop: 14, gap: 40 }}>
            {dates.map((x) => (
              <div key={x.date + x.ticker} style={{ flex: 1, borderTop: `4px solid ${C.gold}`, paddingTop: 16 }}>
                <div style={{ fontSize: 46, fontWeight: 700 }}>{md(x.date)}{x.ticker && <span style={{ fontSize: 30, color: C.muted }}>　{x.ticker}</span>}</div>
                <div style={{ fontSize: 28, color: C.muted, lineHeight: 1.45, marginTop: 6 }}>{x.text}</div>
              </div>
            ))}
          </div>
        </Rise>
      </Stage>
      <Subtitles t={t} />
    </>
  );
};
