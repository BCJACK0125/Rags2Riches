import React from "react";
import { Ladder, Price } from "../components/charts";
import { Emph, Figure, Headline, Label, ramp, Rise, Stage, Subtitles, useBeats, type SceneProps } from "../components/ui";
import { AGREE, C, CW, md, pct, RATING, SERIF, SPEAKERS } from "../theme";

const stanceColor = (s: string) => (s.includes("偏多") ? C.up : s.includes("偏空") ? C.down : C.muted);

const Side: React.FC<{ who: "bull" | "bear"; active: boolean; lines: { text: string; since: number }[] }> = ({ who, active, lines }) => {
  const sp = SPEAKERS[who];
  const chars = lines.reduce((a, l) => a + l.text.length, 0);
  const size = chars > 110 ? 36 : chars > 75 ? 42 : 48;
  return (
    <div style={{ width: 780, opacity: active ? 1 : lines.length ? 0.55 : 0.25 }}>
      <div style={{ display: "flex", alignItems: "center", gap: 20, color: sp.color, fontSize: 38, fontWeight: 700 }}>
        <div style={{ width: active ? 90 : 40, height: 6, borderRadius: 3, background: sp.color }} />{sp.label}
      </div>
      {lines.map((l) => (
        <Rise key={l.text} since={l.since} style={{ marginTop: 28, fontSize: size, lineHeight: 1.5, fontWeight: 500 }}>
          <Emph text={l.text} color={sp.color} />
        </Rise>
      ))}
    </div>
  );
};

/** One stock in three acts: the case, the argument, the verdict. */
export const DebateScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { frame, cue, since, said } = useBeats(t);
  const argue = Math.max(since("bull"), since("bear")), judge = since("verdict"), act = since("action");
  const rating = RATING[v.rating] ?? RATING.hold;
  const analysts: { key: string; label: string; stance: string }[] = v.analysts ?? [];
  const series: number[] = v.series ?? [];
  const rising = series.length > 1 && series[series.length - 1] >= series[0];
  const w = v.weight ?? {};
  // the conclusion is not given away in the title before the argument has been heard
  const title = judge >= 0 ? t.scene.headline : `${v.name}：該不該${w.from > 0 ? "繼續持有" : "買進"}？`;
  return (
    <>
      <Headline chapter={`焦點辯論　${v.ticker}`} text={title} />
      <Stage opacity={1 - ramp(argue, -8, 10)}>
        <Price values={series} width={1120} height={500} grow={ramp(frame, 10, 60)} color={rising ? C.up : C.down} />
        {series.length > 1 && <div style={{ marginTop: 14 }}><Label size={24}>近 {series.length} 個交易日收盤價（美元）</Label></div>}
        <div style={{ position: "absolute", left: series.length > 1 ? 1210 : 0, top: 0, width: series.length > 1 ? 470 : 1000 }}>
          <Rise since={since("intro")} delay={6}><Label>為什麼看它</Label><div style={{ fontSize: 38, fontWeight: 600, lineHeight: 1.45 }}>{v.why}</div></Rise>
          <div style={{ marginTop: 50 }}>
            {analysts.map((a, i) => (
              <Rise key={a.key} since={since("case")} delay={i * 8} style={{ display: "flex", justifyContent: "space-between", alignItems: "baseline", borderTop: `2px solid ${C.line}`, padding: "18px 0" }}>
                <Label size={32}>{a.label}</Label>
                <div style={{ fontSize: 36, fontWeight: 700, color: stanceColor(a.stance), whiteSpace: "nowrap" }}>{a.stance.split("（")[0].slice(0, 8)}</div>
              </Rise>
            ))}
          </div>
        </div>
      </Stage>
      <Stage opacity={ramp(argue, 0, 12) * (1 - ramp(judge, -8, 10))} style={{ display: "flex", justifyContent: "space-between", paddingTop: 30 }}>
        <Side who="bull" active={cue === "bull"} lines={said("bull")} />
        <div style={{ width: 2, height: 500, background: C.line }} />
        <Side who="bear" active={cue === "bear"} lines={said("bear")} />
      </Stage>
      <Stage opacity={ramp(judge, 0, 12)}>
        <div style={{ display: "flex", gap: 100, height: 300 }}>
          <Rise since={judge} style={{ width: 400 }}>
            <Label>研究結論</Label>
            <div style={{ fontFamily: SERIF, fontSize: 170, fontWeight: 700, color: rating.color, lineHeight: 1.15, whiteSpace: "nowrap" }}>{rating.label}</div>
            <div style={{ display: "flex", gap: 10, alignItems: "center", marginTop: 8 }}>
              <Label>信心</Label>
              {[1, 2, 3, 4, 5].map((k) => <div key={k} style={{ width: 34, height: 10, borderRadius: 5, background: k <= v.conviction ? rating.color : C.line }} />)}
            </div>
          </Rise>
          <Rise since={judge} delay={12} style={{ flex: 1, paddingTop: 24 }}>
            {v.price != null && <Ladder stop={v.stop} price={v.price} target={v.target} renewed={Boolean(v.rule_note)} width={CW - 500} grow={ramp(judge, 20, 30)} />}
            <div style={{ display: "flex", gap: 50, marginTop: 34, paddingLeft: 60 }}>
              {v.upside != null && <Label>到目標 <b style={{ color: C.up }}>{pct(v.upside, true)}</b></Label>}
              {v.downside != null && <Label>到停損 <b style={{ color: C.down }}>{pct(v.downside, true)}</b></Label>}
              {v.reward_risk != null && <Label>賺賠比 <b style={{ color: C.text }}>{v.reward_risk.toFixed(1)}</b></Label>}
              {v.horizon_days != null && <Label>期間 <b style={{ color: C.text }}>{v.horizon_days} 個交易日</b></Label>}
            </div>
          </Rise>
        </div>
        <Rise since={act} style={{ display: "flex", gap: 90, marginTop: 50, borderTop: `2px solid ${C.line}`, paddingTop: 34 }}>
          <Figure label="組合裡的部位" size={70} value={w.from === w.to ? (w.to ? pct(w.to) : "不買進") : `${pct(w.from)} → ${pct(w.to)}`}
            color={w.to > w.from ? C.up : w.to < w.from ? C.down : C.text} />
          <Figure label="風控上限" size={70} value={v.risk?.approved ? pct(v.risk.max_weight) : "不核准"} />
          {v.p_outperform != null && <Figure label="跑贏大盤的機率" size={70} value={pct(v.p_outperform, false, 0)} />}
          <div>
            {v.second?.agreement && <Label size={32} color={C.text}>{AGREE[v.second.agreement]}{v.second.agreement !== "agree" && v.second.rating ? `（認為${RATING[v.second.rating]?.label ?? ""}）` : ""}</Label>}
            {v.catalyst && <div style={{ marginTop: 14, fontSize: 30, color: C.muted, lineHeight: 1.45 }}>下一個關鍵：{md(v.catalyst.date)} {v.catalyst.event}</div>}
          </div>
        </Rise>
      </Stage>
      <Subtitles t={t} quiet={["bull", "bear"]} />
    </>
  );
};
