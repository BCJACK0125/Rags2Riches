import React from "react";
import { Chip, Header, Panel, Subtitles, useSceneState, usePop, type SceneProps } from "../components/common";
import { PriceChart } from "../components/PriceChart";
import { AGREE, C, money, pct, RATING, SPEAKERS } from "../theme";
import type { Speaker } from "../schema";

const STANCE_COLOR = (s: string) => (s.includes("偏多") ? C.up : s.includes("偏空") ? C.down : C.flat);

const Bubble: React.FC<{ who: Speaker; text: string | null; active: boolean; since: number }> = ({ who, text, active, since }) => {
  const sp = SPEAKERS[who];
  const pop = usePop(since);
  return (
    <div
      style={{
        opacity: text ? pop.opacity * (active ? 1 : 0.62) : 0.28, transform: `translateY(${pop.y}px) scale(${pop.scale})`,
        background: C.panelHi, borderRadius: 26, padding: "20px 26px", border: `3px solid ${active ? sp.color : C.line}`,
        display: "flex", gap: 20, alignItems: "flex-start", height: 148, boxSizing: "border-box",
      }}
    >
      <div
        style={{
          width: 76, height: 76, borderRadius: "50%", background: sp.color, color: C.bg, fontSize: 38, fontWeight: 800,
          display: "flex", alignItems: "center", justifyContent: "center", flexShrink: 0,
          transform: active ? `scale(${1 + 0.05 * Math.sin(since / 4)})` : "none",
        }}
      >
        {sp.glyph}
      </div>
      <div>
        <div style={{ color: sp.color, fontSize: 26, fontWeight: 700 }}>{sp.label}</div>
        <div
          style={{
            fontSize: 30, lineHeight: 1.4, display: "-webkit-box", WebkitLineClamp: 3, WebkitBoxOrient: "vertical", overflow: "hidden",
          }}
        >
          {text ?? "…"}
        </div>
      </div>
    </div>
  );
};

const Stat: React.FC<{ label: string; value: string; color?: string }> = ({ label, value, color = C.text }) => (
  <div style={{ minWidth: 150 }}>
    <div style={{ color: C.muted, fontSize: 24 }}>{label}</div>
    <div style={{ color, fontSize: 44, fontWeight: 800 }}>{value}</div>
  </div>
);

export const DebateScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { frame, cue, since, seen } = useSceneState(t);
  // the most recent statement of that side that has started (a side may speak more than once; the bubble shows the newest)
  const lineOf = (cue: string) => {
    let last: string | null = null;
    t.scene.lines.forEach((l, i) => {
      if (l.cue === cue && frame >= t.lines[i].start) last = l.text;
    });
    return last;
  };
  const bull = lineOf("bull"), bear = lineOf("bear"), verdict = lineOf("verdict");
  const rating = RATING[v.rating] ?? RATING.hold;
  const verdictPop = usePop(since("verdict"));
  const riskPop = usePop(since("risk"));
  const price = v.series?.[v.series.length - 1];

  return (
    <>
      <Header
        chapter="焦點辯論"
        title={`${v.name}　${v.ticker}`}
        right={
          seen.has("verdict") ? (
            <Chip label={`${rating.arrow} ${rating.label}・信心 ${v.conviction}/5`} color={rating.color} size={38} solid />
          ) : price != null ? (
            <div style={{ fontSize: 44, fontWeight: 800 }}>${money(price)}</div>
          ) : null
        }
      />

      {/* chart + analyst stances */}
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 900, height: 470 }}>
        <PriceChart series={v.series ?? []} target={v.target} stop={v.stop} width={844} height={300} drawBy={75}
          showLevels={seen.has("verdict")} />
        <div style={{ display: "flex", gap: 14, marginTop: 14 }}>
          {(v.analysts ?? []).map((a: { key: string; label: string; stance: string }) => {
            const on = seen.has(a.key);
            return (
              <div key={a.key} style={{ opacity: on ? 1 : 0.25, flex: 1 }}>
                <div style={{ color: C.muted, fontSize: 24 }}>{a.label}</div>
                <Chip label={a.stance} color={STANCE_COLOR(a.stance)} size={28} />
              </div>
            );
          })}
        </div>
      </Panel>

      {/* debate */}
      <div style={{ position: "absolute", left: 1010, top: 150, width: 830, display: "flex", flexDirection: "column", gap: 22 }}>
        <Bubble who="bull" text={bull} active={cue === "bull"} since={since("bull")} />
        <Bubble who="bear" text={bear} active={cue === "bear"} since={since("bear")} />
        <Bubble who="manager" text={verdict} active={cue === "verdict"} since={since("verdict")} />
      </div>

      {/* verdict strip */}
      <div
        style={{
          position: "absolute", left: 80, top: 650, width: 1760, height: 190, display: "flex", gap: 24, alignItems: "stretch",
          opacity: 0.18 + 0.82 * verdictPop.opacity, transform: `translateY(${verdictPop.y}px)`,
        }}
      >
        <Panel style={{ flex: 1.5, display: "flex", gap: 20, justifyContent: "space-around", alignItems: "center" }}>
          <Stat label="目標價" value={money(v.target)} color={C.up} />
          <Stat label="停損價" value={v.stop == null ? "—" : money(v.stop)} color={C.down} />
          <Stat label="期間" value={`${v.horizon_days} 日`} />
        </Panel>
        <Panel style={{ flex: 1, opacity: riskPop.opacity }}>
          <div style={{ color: C.muted, fontSize: 24 }}>二審與風控</div>
          <div style={{ display: "flex", gap: 12, marginTop: 10, flexWrap: "wrap" }}>
            {v.second?.agreement && (
              <Chip label={AGREE[v.second.agreement]} color={v.second.agreement === "agree" ? C.up : C.gold} size={26} />
            )}
            <Chip
              label={v.risk?.approved ? `風控上限 ${pct(v.risk.max_weight, false, 1)}` : "風控不核准"}
              color={v.risk?.approved ? C.flat : C.down} size={26}
            />
          </div>
        </Panel>
        {v.panel && (
          <Panel style={{ flex: 1.4, opacity: riskPop.opacity }}>
            <div style={{ color: C.muted, fontSize: 24 }}>大師團（實驗）　共識 {v.panel.score > 0 ? "+" : ""}{v.panel.score.toFixed(2)}</div>
            <div style={{ display: "flex", gap: 10, marginTop: 10, flexWrap: "wrap" }}>
              {v.panel.members.map((m: { name: string; rating: string }) => (
                <Chip key={m.name} label={`${m.name}${RATING[m.rating === "avoid" ? "avoid" : m.rating]?.label ?? m.rating}`}
                  color={m.rating === "buy" ? C.up : m.rating === "avoid" ? C.down : C.flat} size={24} />
              ))}
            </div>
          </Panel>
        )}
      </div>
      <Subtitles t={t} />
      <span style={{ display: "none" }}>{frame}</span>
    </>
  );
};
