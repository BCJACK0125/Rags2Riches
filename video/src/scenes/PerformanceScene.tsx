import React from "react";
import { Lines } from "../components/charts";
import { Figure, Headline, Label, ramp, Rise, Stage, Subtitles, useBeats, type SceneProps } from "../components/ui";
import { C, pct } from "../theme";

export const PerformanceScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { frame, since } = useBeats(t);
  const ai: { nav: number; bench: number }[] = v.nav?.ai ?? [];
  const quant: { nav: number }[] = v.nav?.quant ?? [];
  const rec = v.record;
  return (
    <>
      <Headline chapter={t.scene.chapter} text={t.scene.headline} />
      <Stage style={{ display: "flex", gap: 90 }}>
        <div>
          {ai.length > 1 ? (
            <Lines width={1170} height={500} padR={300} grow={ramp(frame, 12, 70)} series={[
              { label: "AI 基金", values: ai.map((x) => x.nav), color: C.gold, width: 7 },
              { label: "SPY", values: ai.map((x) => x.bench), color: C.text, width: 3 },
              { label: "純量化", values: quant.map((x) => x.nav), color: C.flat, width: 3 }]} />
          ) : <div style={{ width: 1170, fontSize: 44, color: C.muted, marginTop: 180 }}>剛成立，還沒有曲線可以看</div>}
          <div style={{ marginTop: 14 }}><Label size={24}>成立 {v.days ?? "—"} 個交易日的累積報酬，紙上交易</Label></div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 40 }}>
          <Rise since={since("nav")} delay={8}>
            <Figure label="AI 基金最大回撤" value={pct(v.funds?.[0]?.max_drawdown)} size={72} note={v.funds?.[1] ? `純量化 ${pct(v.funds[1].max_drawdown)}` : undefined} />
          </Rise>
          {rec && (
            <Rise since={since("record")}>
              <Figure label="研究主管的預測命中率" value={pct(rec.hits / rec.n, false, 0)} color={C.gold} size={120} note={`${rec.n} 筆到期，命中 ${rec.hits} 筆`} />
              <div style={{ width: 380, height: 12, borderRadius: 6, background: C.line, marginTop: 18, position: "relative" }}>
                <div style={{ width: `${(rec.hits / rec.n) * 100 * ramp(since("record"), 6, 30)}%`, height: "100%", borderRadius: 6, background: C.gold }} />
                <div style={{ position: "absolute", left: "50%", top: -6, width: 3, height: 24, background: C.text }} />
              </div>
              <div style={{ marginTop: 14 }}><Label size={24}>白線為 50%</Label>{v.today?.n > 0 && <Label size={24}>今天到期 {v.today.n} 筆，命中 {v.today.hits} 筆</Label>}</div>
            </Rise>
          )}
        </div>
      </Stage>
      <Subtitles t={t} />
    </>
  );
};
