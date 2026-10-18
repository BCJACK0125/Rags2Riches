import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { C } from "../theme";

/** Horizontal bar: grows to `value / max` once `since >= 0`. */
export const HBar: React.FC<{
  label: string; value: number; max: number; text: string; color: string; since: number; width: number; height?: number;
}> = ({ label, value, max, text, color, since, width, height = 40 }) => {
  const grow = interpolate(since, [0, 20], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const labelW = 250, textW = 140;
  const barW = Math.max(0, width - labelW - textW - 20);
  return (
    <div style={{ display: "flex", alignItems: "center", height, width, opacity: grow }}>
      <div style={{ width: labelW, fontSize: 28, color: C.text, whiteSpace: "nowrap", overflow: "hidden", textOverflow: "ellipsis" }}>{label}</div>
      <div style={{ width: barW, height: height * 0.55, background: `${C.line}88`, borderRadius: 8, overflow: "hidden" }}>
        <div style={{ width: `${Math.min(1, Math.abs(value) / (max || 1)) * 100 * grow}%`, height: "100%", background: color, borderRadius: 8 }} />
      </div>
      <div style={{ width: textW, textAlign: "right", fontSize: 28, fontWeight: 700, color }}>{text}</div>
    </div>
  );
};

/** Ring chart of {label, value, color} slices (values sum to ≤ 1). */
export const Donut: React.FC<{ slices: { label: string; value: number; color: string }[]; size: number; center?: React.ReactNode; since: number }> = ({
  slices, size, center, since,
}) => {
  const r = size * 0.38, sw = size * 0.16, cx = size / 2, circ = 2 * Math.PI * r;
  const grow = interpolate(since, [0, 30], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  let acc = 0;
  return (
    <div style={{ position: "relative", width: size, height: size }}>
      <svg width={size} height={size} style={{ transform: "rotate(-90deg)" }}>
        <circle cx={cx} cy={cx} r={r} fill="none" stroke={`${C.line}88`} strokeWidth={sw} />
        {slices.map((s, i) => {
          const len = s.value * circ * grow;
          const el = (
            <circle key={i} cx={cx} cy={cx} r={r} fill="none" stroke={s.color} strokeWidth={sw}
              strokeDasharray={`${Math.max(0, len - 3)} ${circ}`} strokeDashoffset={-acc * circ * grow} />
          );
          acc += s.value;
          return el;
        })}
      </svg>
      <div style={{ position: "absolute", inset: 0, display: "flex", alignItems: "center", justifyContent: "center", textAlign: "center" }}>{center}</div>
    </div>
  );
};

/** Several series rebased to 100 at the first point; line draws left to right. */
export const MultiLine: React.FC<{
  series: { label: string; values: number[]; color: string }[]; width: number; height: number; drawBy?: number;
}> = ({ series, width, height, drawBy = 60 }) => {
  const frame = useCurrentFrame();
  const rebased = series.map((s) => ({ ...s, values: s.values.map((v) => (v / s.values[0]) * 100) })).filter((s) => s.values.length > 1);
  if (!rebased.length) return null;
  const all = rebased.flatMap((s) => s.values);
  const lo = Math.min(...all), hi = Math.max(...all), span = hi - lo || 1;
  const padL = 20, padR = 230, padT = 30, padB = 20;
  const n = Math.max(...rebased.map((s) => s.values.length));
  const x = (i: number) => padL + (i / (n - 1)) * (width - padL - padR);
  const y = (v: number) => padT + (1 - (v - lo) / span) * (height - padT - padB);
  const shown = Math.max(2, Math.round(interpolate(frame, [0, drawBy], [2, n], { extrapolateRight: "clamp" })));
  return (
    <svg width={width} height={height}>
      <line x1={padL} x2={width - padR} y1={y(100)} y2={y(100)} stroke={C.line} strokeDasharray="8 8" strokeWidth={2} />
      {rebased.map((s, si) => {
        const vals = s.values.slice(0, shown);
        const last = vals[vals.length - 1];
        // keep end labels apart: push a label down when an earlier series ends within 34px of it
        let ly = y(last);
        rebased.slice(0, si).forEach((o) => {
          const oy = y(o.values[Math.min(shown, o.values.length) - 1]);
          if (Math.abs(oy - ly) < 34) ly = oy + 34;
        });
        return (
          <g key={s.label}>
            <polyline points={vals.map((v, i) => `${x(i)},${y(v)}`).join(" ")} fill="none" stroke={s.color} strokeWidth={5} strokeLinejoin="round" />
            <circle cx={x(vals.length - 1)} cy={y(last)} r={8} fill={s.color} />
            <text x={x(n - 1) + 16} y={ly + 9} fill={s.color} fontSize={28} fontWeight={800}>
              {s.label} {(last - 100 >= 0 ? "+" : "") + (last - 100).toFixed(1)}%
            </text>
          </g>
        );
      })}
    </svg>
  );
};
