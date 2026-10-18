import React from "react";
import { interpolate, useCurrentFrame } from "remotion";
import { C, money } from "../theme";

type Props = {
  series: number[];
  target?: number | null;
  stop?: number | null;
  width: number;
  height: number;
  /** frame (scene-relative) at which the line finishes drawing */
  drawBy?: number;
  showLevels: boolean;
};

export const PriceChart: React.FC<Props> = ({ series, target, stop, width, height, drawBy = 60, showLevels }) => {
  const frame = useCurrentFrame();
  if (series.length < 2) return null;
  const padL = 30, padR = 170, padT = 24, padB = 24;
  const levels = [target, stop].filter((x): x is number => typeof x === "number");
  const all = [...series, ...(showLevels ? levels : [])];
  const lo = Math.min(...all), hi = Math.max(...all);
  const span = hi - lo || 1;
  const x = (i: number) => padL + (i / (series.length - 1)) * (width - padL - padR);
  const y = (v: number) => padT + (1 - (v - lo) / span) * (height - padT - padB);
  const shown = Math.max(2, Math.round(interpolate(frame, [0, drawBy], [2, series.length], { extrapolateRight: "clamp" })));
  const pts = series.slice(0, shown).map((v, i) => `${x(i)},${y(v)}`).join(" ");
  const last = series[shown - 1];
  const up = series[shown - 1] >= series[0];
  const color = up ? C.up : C.down;
  const levelLine = (v: number, label: string, col: string) => (
    <g key={label}>
      <line x1={padL} x2={width - padR} y1={y(v)} y2={y(v)} stroke={col} strokeWidth={2.5} strokeDasharray="10 8" />
      <text x={width - padR + 14} y={y(v) + 8} fill={col} fontSize={26} fontWeight={700}>
        {label} {money(v)}
      </text>
    </g>
  );
  return (
    <svg width={width} height={height}>
      {[0.25, 0.5, 0.75].map((f) => (
        <line key={f} x1={padL} x2={width - padR} y1={padT + f * (height - padT - padB)} y2={padT + f * (height - padT - padB)}
          stroke={C.line} strokeWidth={1} />
      ))}
      <polyline points={pts} fill="none" stroke={color} strokeWidth={5} strokeLinejoin="round" strokeLinecap="round" />
      <circle cx={x(shown - 1)} cy={y(last)} r={9} fill={color} />
      <text x={width - padR + 14} y={y(last) + (showLevels ? -14 : 8)} fill={C.text} fontSize={28} fontWeight={800}>
        {money(last)}
      </text>
      {showLevels && target != null && levelLine(target, "目標", C.up)}
      {showLevels && stop != null && levelLine(stop, "停損", C.down)}
    </svg>
  );
};
