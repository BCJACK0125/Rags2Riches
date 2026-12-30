import React from "react";
import { C, money, pct } from "../theme";

/** Lines on one scale (rebased to 0% at the start), labelled at their ends. `grow` 0 → 1 draws them. */
export const Lines: React.FC<{
  series: { label: string; values: number[]; color: string; width?: number }[]; width: number; height: number; grow: number; padR?: number;
}> = ({ series, width, height, grow, padR = 250 }) => {
  const rows = series.filter((s) => s.values.length > 1).map((s) => ({ ...s, values: s.values.map((v) => v / s.values[0] - 1) }));
  if (!rows.length) return null;
  const all = rows.flatMap((s) => s.values).concat(0);
  const lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1;
  const top = 24, bottom = 24;
  const y = (v: number) => top + (1 - (v - lo) / span) * (height - top - bottom);
  // labels keep 40px between each other, in the order of the values, and stay inside the picture
  const ends = rows.map((s, i) => ({ i, y: y(s.values[s.values.length - 1]) })).sort((a, b) => a.y - b.y);
  ends.forEach((e, k) => { if (k) e.y = Math.max(e.y, ends[k - 1].y + 40); });
  const over = Math.max(0, ends[ends.length - 1].y - (height - 14));
  const labelY = Object.fromEntries(ends.map((e) => [e.i, e.y - over]));
  return (
    <svg width={width} height={height} style={{ overflow: "visible" }}>
      <line x1={0} x2={width - padR} y1={y(0)} y2={y(0)} stroke={C.line} strokeWidth={2} strokeDasharray="4 8" />
      {rows.map((s, i) => {
        const x = (k: number) => (k / (s.values.length - 1)) * (width - padR);
        const n = Math.max(2, Math.ceil(grow * s.values.length));
        const vals = s.values.slice(0, n);
        return (
          <g key={s.label}>
            <polyline points={vals.map((v, k) => `${x(k)},${y(v)}`).join(" ")} fill="none" stroke={s.color} strokeWidth={s.width ?? 5}
              strokeLinejoin="round" strokeLinecap="round" />
            <circle cx={x(n - 1)} cy={y(vals[n - 1])} r={8} fill={s.color} />
            <text x={width - padR + 24} y={labelY[i] + 11} fill={s.color} fontSize={32} fontWeight={700} opacity={Math.max(0, grow * 4 - 3)}>
              {s.label} {pct(s.values[s.values.length - 1], true)}
            </text>
          </g>
        );
      })}
    </svg>
  );
};

/** One price series with a soft area under it. */
export const Price: React.FC<{ values: number[]; width: number; height: number; grow: number; color: string }> = ({ values, width, height, grow, color }) => {
  if (values.length < 2) return null;
  const padR = 130, lo = Math.min(...values), hi = Math.max(...values), span = hi - lo || 1;
  const x = (k: number) => (k / (values.length - 1)) * (width - padR);
  const y = (v: number) => 30 + (1 - (v - lo) / span) * (height - 80);
  const n = Math.max(2, Math.ceil(grow * values.length));
  const pts = values.slice(0, n).map((v, k) => `${x(k)},${y(v)}`).join(" ");
  return (
    <svg width={width} height={height} style={{ overflow: "visible" }}>
      <defs>
        <linearGradient id="area" x1="0" x2="0" y1="0" y2="1">
          <stop offset="0" stopColor={color} stopOpacity={0.28} />
          <stop offset="1" stopColor={color} stopOpacity={0} />
        </linearGradient>
      </defs>
      <polygon points={`0,${height} ${pts} ${x(n - 1)},${height}`} fill="url(#area)" />
      <polyline points={pts} fill="none" stroke={color} strokeWidth={5} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={x(n - 1)} cy={y(values[n - 1])} r={9} fill={color} />
      <text x={x(n - 1) + 22} y={y(values[n - 1]) + 12} fill={C.text} fontSize={36} fontWeight={700}>{money(values[n - 1])}</text>
    </svg>
  );
};

/** Stop – price – target on one line: how much can be lost and won from here. */
export const Ladder: React.FC<{ stop: number | null; price: number; target: number | null; width: number; grow: number; renewed?: boolean }> = ({ stop, price, target, width, grow, renewed }) => {
  const pts = [stop, price, target].filter((v): v is number => v != null);
  const lo = Math.min(...pts), hi = Math.max(...pts), span = hi - lo || 1;
  const inset = 90;
  // keep the three labels at least 210px apart even when the price sits next to a level
  const raw = (v: number) => inset + ((v - lo) / span) * (width - inset * 2);
  const inner = pts.length === 3 && price > lo && price < hi;
  const px = inner ? Math.min(width - inset - 210, Math.max(inset + 210, raw(price))) : raw(price);
  const mark = (at: number, value: number, label: string, color: string) => (
    <g key={label}>
      <circle cx={at} cy={90} r={13} fill={color} />
      <text x={at} y={48} textAnchor="middle" fill={color} fontSize={44} fontWeight={700}>{money(value)}</text>
      <text x={at} y={142} textAnchor="middle" fill={C.muted} fontSize={28}>{label}</text>
    </g>
  );
  const seg = (a: number, b: number, color: string) => <line x1={a} x2={a + (b - a) * grow} y1={90} y2={90} stroke={color} strokeWidth={10} strokeLinecap="round" />;
  return (
    <svg width={width} height={160} style={{ overflow: "visible" }}>
      {stop != null && seg(px, raw(stop), C.down)}
      {target != null && seg(px, raw(target), C.up)}
      {stop != null && mark(raw(stop), stop, renewed ? "新停損" : "停損", C.down)}
      {target != null && mark(raw(target), target, renewed ? "新目標" : "目標", C.up)}
      {mark(px, price, "現價", C.text)}
    </svg>
  );
};

/** Bars to the left and right of a shared zero line. */
export const Diverging: React.FC<{ label: string; value: number; max: number; grow: number; width: number; height: number; strong?: boolean }> = ({
  label, value, max, grow, width, height, strong,
}) => {
  const labelW = 180, valueW = 130, half = (width - labelW - valueW) / 2;
  const len = (Math.abs(value) / (max || 1)) * half * grow;
  const color = value >= 0 ? C.up : C.down;
  return (
    <div style={{ position: "relative", height, width, fontSize: 28, lineHeight: `${height}px`, whiteSpace: "nowrap" }}>
      <span style={{ color: strong ? C.text : C.muted, fontWeight: strong ? 700 : 400 }}>{label}</span>
      <div style={{ position: "absolute", left: labelW + half, top: 0, width: 2, height, background: C.line }} />
      <div style={{ position: "absolute", top: height * 0.25, height: height * 0.5, borderRadius: 3, background: color, opacity: strong ? 1 : 0.55,
        left: labelW + half + (value >= 0 ? 2 : -len), width: len }} />
      <span style={{ position: "absolute", right: 0, color, fontWeight: strong ? 700 : 500, fontVariantNumeric: "tabular-nums", opacity: grow }}>{pct(value, true)}</span>
    </div>
  );
};

/** Invested part and cash as one bar. */
export const Split: React.FC<{ value: number; width: number; height: number; ghost?: number }> = ({ value, width, height, ghost }) => (
  <div style={{ position: "relative", width, height, borderRadius: height / 2, background: C.line, overflow: "hidden" }}>
    <div style={{ width: `${value * 100}%`, height: "100%", background: C.gold }} />
    {ghost != null && <div style={{ position: "absolute", left: `calc(${ghost * 100}% - 2px)`, top: 0, width: 4, height, background: C.bg }} />}
  </div>
);
