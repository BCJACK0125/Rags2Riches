import React from "react";
import { Diverging, Lines } from "../components/charts";
import { Figure, Headline, Label, ramp, Rise, Stage, Subtitles, useBeats, type SceneProps } from "../components/ui";
import { C, pct } from "../theme";

const Gauge: React.FC<{ label: string; at: number; note: string }> = ({ label, at, note }) => (
  <div style={{ width: 500 }}>
    <div style={{ height: 8, borderRadius: 4, background: C.line, position: "relative" }}>
      <div style={{ position: "absolute", left: `calc(${Math.min(1, Math.max(0, at)) * 100}% - 11px)`, top: -7, width: 22, height: 22, borderRadius: 11, background: C.gold }} />
    </div>
    <div style={{ display: "flex", justifyContent: "space-between", marginTop: 14 }}><Label size={24}>{label}</Label><Label size={24}>{note}</Label></div>
  </div>
);

/** Three pictures one after the other: the index, the risk gauges, the sectors. */
export const MarketScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { frame, since } = useBeats(t);
  const r = since("risk"), s = since("sectors"), end = since("read");
  const has = (cue: string) => t.scene.lines.some((l) => l.cue === cue);
  const outIndex = 1 - ramp(r, -8, 10), outRisk = has("sectors") ? 1 - ramp(s, -8, 10) : 1;
  const secs: { zh: string; ret_1m: number }[] = v.sectors ?? [];
  const max = Math.max(0.01, ...secs.map((x) => Math.abs(x.ret_1m)));
  const b = v.breadth ?? {};
  const [spy, qqq] = v.indexes ?? [{}, {}];
  return (
    <>
      <Headline chapter={t.scene.chapter} text={t.scene.headline} />
      <Stage opacity={outIndex}>
        <Lines width={1240} height={500} grow={ramp(frame, 12, 70)} series={[
          { label: "SPY", values: v.spy ?? [], color: C.gold }, { label: "QQQ", values: v.qqq ?? [], color: C.flat }]} />
        <div style={{ marginTop: 14 }}><Label size={24}>近 60 個交易日漲跌，虛線為起點</Label></div>
        <div style={{ position: "absolute", left: 1340, top: 10, display: "flex", flexDirection: "column", gap: 44 }}>
          {[["SPY 近五日", spy], ["QQQ 近五日", qqq]].map(([label, x], i) => (
            <Rise key={label} since={since("index")} delay={8 + i * 10}>
              <Figure label={label} value={pct(x?.ret_5d, true)} color={(x?.ret_5d ?? 0) >= 0 ? C.up : C.down}
                note={x?.gap_to_sma200 == null ? undefined : `${x.gap_to_sma200 >= 0 ? "高於" : "低於"} 200 日均線 ${pct(Math.abs(x.gap_to_sma200))}`} />
            </Rise>
          ))}
        </div>
      </Stage>
      <Stage opacity={ramp(r, 0, 12) * outRisk} style={{ display: "flex", gap: 90, alignItems: "center" }}>
        {v.vix && <Rise since={r} delay={2}><Figure label="VIX 恐慌指數" value={v.vix.last.toFixed(1)} note={`五日變化 ${v.vix.chg_5d > 0 ? "+" : "−"}${Math.abs(v.vix.chg_5d).toFixed(1)}`} size={130} />
          <div style={{ height: 40 }} /><Gauge label="半年低點" note="半年高點" at={v.vix.pct_of_6m_range ?? 0} /></Rise>}
        {v.us10y && <Rise since={r} delay={14}><Figure label="美國十年期公債殖利率" value={`${v.us10y.last.toFixed(2)}%`} note={`一個月變化 ${v.us10y.chg_1m > 0 ? "+" : "−"}${Math.abs(v.us10y.chg_1m).toFixed(2)}`} size={130} />
          <div style={{ height: 40 }} /><Gauge label="半年低點" note="半年高點" at={v.us10y.pct_of_6m_range ?? 0} /></Rise>}
        <Rise since={r} delay={26}><Figure label="站上 50 日均線的個股" value={pct(b.pct_above_50d, false, 0)} note={`站上 200 日均線 ${pct(b.pct_above_200d, false, 0)}`} size={130} />
          <div style={{ height: 40 }} /><Gauge label="0%" note="100%" at={b.pct_above_50d ?? 0} /></Rise>
      </Stage>
      {has("sectors") && (
        <Stage opacity={ramp(s, 0, 12)}>
          <div style={{ display: "flex", gap: 110 }}>
            <div>
              {secs.map((x, i) => (
                <Diverging key={x.zh} label={x.zh} value={x.ret_1m} max={max} width={1080} height={50} grow={ramp(s, i * 2, 24)}
                  strong={i === 0 || i === secs.length - 1} />
              ))}
              <div style={{ marginTop: 8 }}><Label size={24}>各產業個股近一個月漲跌中位數</Label></div>
            </div>
            <Rise since={end} style={{ marginTop: 130 }}>
              <Label size={32}>總經分析師的判斷</Label>
              <div style={{ fontSize: 100, fontWeight: 700, color: C.gold, lineHeight: 1.3, whiteSpace: "nowrap" }}>{v.stance || "中性"}</div>
            </Rise>
          </div>
        </Stage>
      )}
      <Subtitles t={t} />
    </>
  );
};
