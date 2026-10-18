import React from "react";
import { Chip, Header, Panel, Subtitles, useSceneState, usePop, type SceneProps } from "../components/common";
import { HBar, MultiLine } from "../components/charts";
import { C, pct, SECTOR_ZH } from "../theme";

const Meter: React.FC<{ label: string; value: string; sub?: string; color?: string }> = ({ label, value, sub, color = C.text }) => (
  <div style={{ flex: 1 }}>
    <div style={{ color: C.muted, fontSize: 26 }}>{label}</div>
    <div style={{ fontSize: 64, fontWeight: 800, color, lineHeight: 1.1 }}>{value}</div>
    {sub && <div style={{ fontSize: 26, color: C.muted }}>{sub}</div>}
  </div>
);

export const MarketScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { sinceLine } = useSceneState(t);
  const a = usePop(sinceLine(0)), b = usePop(sinceLine(1)), c = usePop(sinceLine(2));
  const br = v.breadth ?? {};
  const secs: { name: string; ret_1m: number }[] = v.sectors ?? [];
  const maxSec = Math.max(0.01, ...secs.map((s) => Math.abs(s.ret_1m ?? 0)));
  return (
    <>
      <Header chapter="市場環境" title="大盤與風險氣氛" right={v.stance ? <Chip label={v.stance} color={C.down} size={38} solid /> : null} />
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 1000, height: 360, opacity: a.opacity, transform: `translateY(${a.y}px)` }}>
        <div style={{ color: C.muted, fontSize: 26, marginBottom: 6 }}>近 60 日走勢（起點 = 100）　SPY 五日 {pct(v.spy_5d, true)}　QQQ 五日 {pct(v.qqq_5d, true)}</div>
        <MultiLine width={944} height={290} drawBy={90} series={[
          { label: "SPY", values: v.spy ?? [], color: C.flat },
          { label: "QQQ", values: v.qqq ?? [], color: C.gold },
        ]} />
      </Panel>
      <div style={{ position: "absolute", left: 1110, top: 150, width: 730, opacity: b.opacity, transform: `translateY(${b.y}px)` }}>
        <Panel style={{ height: 360 }}>
          <div style={{ display: "flex", gap: 20 }}>
            <Meter label="VIX 恐慌指數" value={v.vix ? v.vix.last.toFixed(1) : "—"} sub={v.vix ? `五日 ${v.vix.chg_5d > 0 ? "▲" : "▼"} ${Math.abs(v.vix.chg_5d).toFixed(1)}` : ""} color={C.down} />
            <Meter label="10 年期殖利率" value={v.us10y ? `${v.us10y.last.toFixed(2)}%` : "—"} sub={v.us10y ? `一個月 ${v.us10y.chg_1m > 0 ? "▲" : "▼"} ${Math.abs(v.us10y.chg_1m).toFixed(2)}` : ""} />
          </div>
          <div style={{ marginTop: 22 }}>
            <HBar label="站上 50 日線" value={br.pct_above_50d ?? 0} max={1} text={pct(br.pct_above_50d, false, 0)} color={C.flat} since={sinceLine(1) - 10} width={670} />
            <HBar label="站上 200 日線" value={br.pct_above_200d ?? 0} max={1} text={pct(br.pct_above_200d, false, 0)} color={C.flat} since={sinceLine(1) - 20} width={670} />
            <HBar label="近 52 週高點" value={br.pct_within_5pct_of_52w_high ?? 0} max={1} text={pct(br.pct_within_5pct_of_52w_high, false, 0)} color={C.up} since={sinceLine(1) - 30} width={670} />
          </div>
        </Panel>
      </div>
      <Panel style={{ position: "absolute", left: 80, top: 540, width: 1760, height: 330, opacity: c.opacity, transform: `translateY(${c.y}px)` }}>
        <div style={{ color: C.muted, fontSize: 26, marginBottom: 8 }}>產業輪動：近一個月漲跌中位數</div>
        <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", columnGap: 50 }}>
          {secs.slice(0, 10).map((s, i) => (
            <HBar key={s.name} label={SECTOR_ZH[s.name] ?? s.name} value={s.ret_1m} max={maxSec} text={pct(s.ret_1m, true)}
              color={s.ret_1m >= 0 ? C.up : C.down} since={sinceLine(2) - i * 3} width={830} height={34} />
          ))}
        </div>
      </Panel>
      <Subtitles t={t} />
    </>
  );
};
