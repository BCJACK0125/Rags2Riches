import React from "react";
import { Chip, Header, Panel, Subtitles, useSceneState, usePop, type SceneProps } from "../components/common";
import { Donut, HBar, MultiLine } from "../components/charts";
import { C, money, pct, RATING } from "../theme";

const CLAMP2: React.CSSProperties = { display: "-webkit-box", WebkitLineClamp: 2, WebkitBoxOrient: "vertical", overflow: "hidden" };

export const QuantScene: React.FC<SceneProps> = ({ t }) => {
  const { sinceLine } = useSceneState(t);
  const picks: { ticker: string; name: string; score: number; rank: number }[] = t.scene.visual.picks ?? [];
  const max = Math.max(0.1, ...picks.map((p) => p.score));
  return (
    <>
      <Header chapter="量化初篩" title="因子分數前十名" />
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 1760, height: 690 }}>
        {picks.map((p, i) => (
          <HBar key={p.ticker} label={`${p.rank}. ${p.ticker}　${p.name}`} value={p.score} max={max} text={p.score.toFixed(2)}
            color={i < 3 ? C.gold : C.flat} since={sinceLine(0) - i * 4} width={1704} height={64} />
        ))}
      </Panel>
      <Subtitles t={t} />
    </>
  );
};

export const OthersScene: React.FC<SceneProps> = ({ t }) => {
  const { sinceLine } = useSceneState(t);
  const rows: { ticker: string; name: string; rating: string; conviction: number; approved: boolean; max_weight: number }[] = t.scene.visual.rows ?? [];
  return (
    <>
      <Header chapter="其餘標的" title="速覽" />
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 1760, height: 690, display: "flex", flexDirection: "column", gap: 10 }}>
        {rows.slice(0, 9).map((r, i) => {
          const rt = RATING[r.rating] ?? RATING.hold;
          const p = usePop(sinceLine(0) - i * 5);
          return (
            <div key={r.ticker} style={{ display: "flex", alignItems: "center", gap: 28, height: 62, opacity: p.opacity, transform: `translateY(${p.y}px)` }}>
              <div style={{ width: 130, fontSize: 36, fontWeight: 800 }}>{r.ticker}</div>
              <div style={{ width: 520, fontSize: 30, color: C.muted, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{r.name}</div>
              <Chip label={`${rt.arrow} ${rt.label}`} color={rt.color} size={28} />
              <div style={{ fontSize: 28, color: C.muted, width: 150 }}>信心 {r.conviction}/5</div>
              <div style={{ fontSize: 28, color: r.approved ? C.flat : C.down }}>{r.approved ? `風控上限 ${pct(r.max_weight, false, 1)}` : "風控不核准"}</div>
            </div>
          );
        })}
        {rows.length > 9 && <div style={{ fontSize: 28, color: C.muted }}>另有 {rows.length - 9} 檔…</div>}
      </Panel>
      <Subtitles t={t} />
    </>
  );
};

export const DecisionScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { sinceLine } = useSceneState(t);
  const target: { ticker: string; weight: number }[] = (v.target ?? []).filter((x: { weight: number }) => x.weight > 0);
  const palette = [C.up, C.flat, C.gold, C.purple, "#5EC2D9", "#E58AB4", "#9AD36A", "#F08A5D"];
  const cash = v.cash ?? Math.max(0, 1 - target.reduce((a, x) => a + x.weight, 0));
  const slices = [...target.map((x, i) => ({ label: x.ticker, value: x.weight, color: palette[i % palette.length] })), { label: "現金", value: cash, color: "#4A6585" }];
  const d = usePop(sinceLine(0));
  const o = usePop(sinceLine(1));
  return (
    <>
      <Header chapter="CIO 決策" title="今天的組合" right={<Chip label={v.stance} color={C.gold} size={38} solid />} />
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 860, height: 690, display: "flex", alignItems: "center", justifyContent: "center", gap: 36, opacity: d.opacity }}>
        <Donut size={430} since={sinceLine(0)} slices={slices} center={<div><div style={{ fontSize: 28, color: C.muted }}>現金</div><div style={{ fontSize: 72, fontWeight: 800 }}>{pct(cash, false, 0)}</div></div>} />
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {slices.slice(0, 9).map((s) => (
            <div key={s.label} style={{ display: "flex", alignItems: "center", gap: 12, fontSize: 28 }}>
              <div style={{ width: 18, height: 18, borderRadius: 4, background: s.color }} />
              <div style={{ width: 90 }}>{s.label}</div><div style={{ fontWeight: 700 }}>{pct(s.value, false, 0)}</div>
            </div>
          ))}
        </div>
      </Panel>
      <Panel style={{ position: "absolute", left: 980, top: 150, width: 860, height: 690, opacity: o.opacity, transform: `translateY(${o.y}px)` }}>
        <div style={{ color: C.muted, fontSize: 28 }}>明天開盤</div>
        {(v.pending ?? []).length === 0 ? (
          <div style={{ fontSize: 48, fontWeight: 800, marginTop: 12 }}>不下單，維持現狀</div>
        ) : (
          (v.pending as { ticker: string; side: string; shares?: number; target_weight?: number }[]).slice(0, 8).map((p) => (
            <div key={p.ticker + p.side} style={{ fontSize: 34, marginTop: 10 }}>
              <span style={{ color: p.side === "buy" ? C.up : C.down, fontWeight: 800 }}>{p.side === "buy" ? "買進" : "賣出"}</span>　{p.ticker}
            </div>
          ))
        )}
        <div style={{ color: C.muted, fontSize: 28, marginTop: 30 }}>CIO 的判斷</div>
        <div style={{ fontSize: 32, lineHeight: 1.5, marginTop: 8 }}>{v.view}</div>
      </Panel>
      <Subtitles t={t} />
    </>
  );
};

export const MemoryScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { sinceLine } = useSceneState(t);
  const wl: { ticker: string; reason: string; expires?: string }[] = v.watchlist ?? [];
  const todos: { due: string; task: string }[] = v.todos ?? [];
  const a = usePop(sinceLine(0)), b = usePop(sinceLine(Math.min(1, t.lines.length - 1)));
  return (
    <>
      <Header chapter="記憶與待辦" title="之後要回頭看的事" />
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 860, height: 690, opacity: a.opacity, transform: `translateY(${a.y}px)` }}>
        <div style={{ color: C.gold, fontSize: 32, fontWeight: 700, marginBottom: 14 }}>新增觀察名單（{wl.length}）</div>
        {wl.slice(0, 5).map((w, i) => (
          <div key={w.ticker + i} style={{ display: "flex", gap: 20, marginBottom: 14, fontSize: 28, lineHeight: 1.35 }}>
            <div style={{ width: 130, fontSize: 34, fontWeight: 800 }}>{w.ticker}</div>
            <div style={{ color: C.muted, ...CLAMP2 }}>{w.reason}</div>
          </div>
        ))}
        {wl.length > 5 && <div style={{ fontSize: 28, color: C.muted }}>另有 {wl.length - 5} 檔…</div>}
      </Panel>
      <Panel style={{ position: "absolute", left: 980, top: 150, width: 860, height: 690, opacity: b.opacity, transform: `translateY(${b.y}px)` }}>
        <div style={{ color: C.gold, fontSize: 32, fontWeight: 700, marginBottom: 14 }}>新增待辦（{todos.length}）</div>
        {todos.slice(0, 5).map((x, i) => (
          <div key={x.due + i} style={{ display: "flex", gap: 20, marginBottom: 14, fontSize: 28, lineHeight: 1.35 }}>
            <div style={{ flexShrink: 0 }}><Chip label={x.due.slice(5)} color={C.flat} size={26} /></div>
            <div style={{ color: C.text, ...CLAMP2 }}>{x.task}</div>
          </div>
        ))}
        {todos.length > 5 && <div style={{ fontSize: 28, color: C.muted }}>另有 {todos.length - 5} 項…</div>}
      </Panel>
      <Subtitles t={t} />
    </>
  );
};

export const PerformanceScene: React.FC<SceneProps> = ({ t }) => {
  const v = t.scene.visual;
  const { sinceLine } = useSceneState(t);
  const ai = (v.nav?.ai ?? []) as { nav: number; bench: number }[];
  const quant = (v.nav?.quant ?? []) as { nav: number }[];
  const p1 = usePop(sinceLine(0)), p2 = usePop(sinceLine(1));
  return (
    <>
      <Header chapter="績效" title="紙上基金 vs SPY" />
      <Panel style={{ position: "absolute", left: 80, top: 150, width: 1100, height: 690, opacity: p1.opacity, transform: `translateY(${p1.y}px)` }}>
        {ai.length > 1 ? (
          <MultiLine width={1044} height={620} series={[
            { label: "AI 基金", values: ai.map((x) => x.nav), color: C.gold },
            { label: "純量化", values: quant.map((x) => x.nav), color: C.flat },
            { label: "SPY", values: ai.map((x) => x.bench), color: C.muted },
          ]} />
        ) : (
          <div style={{ fontSize: 40, color: C.muted, marginTop: 220, textAlign: "center", lineHeight: 1.6 }}>累積的天數還太少<br />淨值曲線從明天開始畫</div>
        )}
      </Panel>
      <div style={{ position: "absolute", left: 1210, top: 150, width: 630, display: "flex", flexDirection: "column", gap: 20, opacity: p2.opacity, transform: `translateY(${p2.y}px)` }}>
        {(v.funds ?? []).map((f: { label: string; perf: { nav: number; total_return: number; excess_return: number; max_drawdown: number } }) => (
          <Panel key={f.label}>
            <div style={{ color: C.muted, fontSize: 28 }}>{f.label}</div>
            <div style={{ fontSize: 56, fontWeight: 800 }}>${money(f.perf.nav)}</div>
            <div style={{ fontSize: 28, color: C.muted }}>
              成立以來 {pct(f.perf.total_return, true)}　超額 {pct(f.perf.excess_return, true)}　最大回撤 {pct(f.perf.max_drawdown)}
            </div>
          </Panel>
        ))}
      </div>
      <Subtitles t={t} />
    </>
  );
};

export const OutroScene: React.FC<SceneProps> = ({ t }) => {
  const { frame } = useSceneState(t);
  const p = usePop(frame);
  return (
    <>
      <div style={{ position: "absolute", left: 160, right: 160, top: 300, textAlign: "center", opacity: p.opacity, transform: `translateY(${p.y}px)` }}>
        <div style={{ fontSize: 84, fontWeight: 800 }}>明天見</div>
        <div style={{ fontSize: 34, color: C.muted, lineHeight: 1.6, marginTop: 30 }}>{t.scene.visual.disclaimer}</div>
      </div>
      <Subtitles t={t} />
    </>
  );
};
