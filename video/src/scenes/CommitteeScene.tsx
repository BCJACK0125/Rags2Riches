import React from "react";
import { Chip, Header, Panel, Subtitles, useSceneState, usePop, type SceneProps } from "../components/common";
import { HBar } from "../components/charts";
import { C, pct } from "../theme";

type W = { ticker: string; weight: number };
const firstSentence = (s: string) => (s || "").replace(/[*#>`]/g, "").split(/(?<=[。！？])/)[0].slice(0, 60);

export const CommitteeScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { sinceLine } = useSceneState(t);
  const diag = v.diag ?? {};
  const draft: W[] = v.draft ?? [], final: W[] = v.final ?? [];
  const names = Array.from(new Set([...draft.map((x) => x.ticker), ...final.map((x) => x.ticker)])).slice(0, 8);
  const get = (list: W[], k: string) => list.find((x) => x.ticker === k)?.weight ?? 0;
  const max = Math.max(0.05, ...draft.map((x) => x.weight), ...final.map((x) => x.weight));
  const d = usePop(sinceLine(0));
  const members: [string, string, string][] = [["aggressive", "積極派", C.up], ["conservative", "保守派", C.down], ["neutral", "中立派", C.flat]];
  return (
    <>
      <Header chapter="風險委員會" title="CIO 草案被挑戰" />
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 900, height: 690, opacity: d.opacity, transform: `translateY(${d.y}px)` }}>
        <div style={{ color: C.muted, fontSize: 26, marginBottom: 10 }}>目標權重：初稿 → 定稿</div>
        {names.map((n, i) => (
          <div key={n} style={{ marginBottom: 6 }}>
            <HBar label={`${n} 初稿`} value={get(draft, n)} max={max} text={pct(get(draft, n), false, 0)} color={C.muted} since={sinceLine(0) - i * 3} width={850} height={34} />
            <HBar label={`${n} 定稿`} value={get(final, n)} max={max} text={pct(get(final, n), false, 0)} color={C.gold} since={sinceLine(Math.max(0, t.lines.length - 2)) - i * 3} width={850} height={34} />
          </div>
        ))}
        {!names.length && <div style={{ fontSize: 36, color: C.muted, marginTop: 200, textAlign: "center" }}>初稿與定稿都是全數現金</div>}
      </Panel>
      <div style={{ position: "absolute", left: 1010, top: 150, width: 830, display: "flex", flexDirection: "column", gap: 18 }}>
        <Panel style={{ display: "flex", gap: 14, flexWrap: "wrap" }}>
          <Chip label={`持股 ${diag.n_positions ?? "—"} 檔`} color={C.flat} size={26} />
          <Chip label={`Beta ${diag.weighted_beta ?? "—"}`} color={C.flat} size={26} />
          <Chip label={`現金 ${pct(diag.cash, false, 0)}`} color={C.flat} size={26} />
          <Chip label={`前三大 ${pct(diag.top3_stock_weight, false, 0)}`} color={C.gold} size={26} />
          <Chip label={`平均相關 ${diag.avg_pairwise_corr ?? "—"}`} color={C.gold} size={26} />
        </Panel>
        {members.map(([k, label, color], i) => {
          const p = usePop(sinceLine(i + 1));
          return (
            <Panel key={k} style={{ opacity: p.opacity, transform: `translateY(${p.y}px)`, borderColor: color, height: 150, boxSizing: "border-box" }}>
              <div style={{ color, fontSize: 28, fontWeight: 700 }}>{label}</div>
              <div style={{ fontSize: 28, lineHeight: 1.4, display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" }}>
                {firstSentence(v.reviews?.[k])}
              </div>
            </Panel>
          );
        })}
      </div>
      <Subtitles t={t} />
    </>
  );
};
