import React from "react";
import { Chip, Panel, Subtitles, useSceneState, usePop, type SceneProps } from "../components/common";
import { C, money, pct } from "../theme";

export const OpenScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { frame, since } = useSceneState(t);
  const title = usePop(frame);
  const funds = usePop(Math.max(since("funds"), -1));
  return (
    <>
      <div style={{ position: "absolute", left: 120, top: 120, opacity: title.opacity, transform: `translateY(${title.y}px)` }}>
        <div style={{ color: C.gold, fontSize: 34, fontWeight: 700, letterSpacing: 4 }}>RAGS2RICHES　美股 AI 研究日報</div>
        <div style={{ fontSize: 150, fontWeight: 800, lineHeight: 1.1, marginTop: 14 }}>{v.date}</div>
        <div style={{ display: "flex", gap: 18, marginTop: 28, flexWrap: "wrap" }}>
          {v.mood && <Chip label={`市場：${v.mood}`} color={C.down} size={36} />}
          <Chip label={`今日決定：${v.stance}`} color={C.gold} size={36} />
          {(v.reasons ?? []).map((r: string) => <Chip key={r} label={r} color={C.flat} size={30} />)}
        </div>
      </div>
      <div
        style={{
          position: "absolute", left: 120, right: 120, top: 560, display: "flex", gap: 28,
          opacity: funds.opacity, transform: `translateY(${funds.y}px)`,
        }}
      >
        {(v.funds ?? []).map((f: { label: string; nav: number; total_return: number }) => (
          <Panel key={f.label} style={{ flex: 1 }}>
            <div style={{ color: C.muted, fontSize: 28 }}>{f.label}</div>
            <div style={{ fontSize: 66, fontWeight: 800 }}>${money(f.nav)}</div>
            <div style={{ fontSize: 32, color: f.total_return >= 0 ? C.up : C.down, fontWeight: 700 }}>
              成立以來 {f.total_return >= 0 ? "▲" : "▼"} {pct(f.total_return, true)}
            </div>
          </Panel>
        ))}
      </div>
      <Subtitles t={t} />
    </>
  );
};
