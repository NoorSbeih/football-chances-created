"use client";

import { useState } from "react";

import { count, num } from "@/lib/format";
import type { PlayerPoint } from "@/lib/types";

const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";
const WIDTH = 720;
const HEIGHT = 520;
const PAD = { top: 28, right: 24, bottom: 48, left: 56 };

export function Scatter({
  sample,
  players,
}: {
  sample: string;
  players: PlayerPoint[];
}) {
  const [active, setActive] = useState<number | null>(null);
  const plotted = players.filter(
    (player) => player.chances_per_90 !== null && player.xt_per_90 !== null,
  );
  const xValues = plotted.map((player) => player.chances_per_90 as number);
  const yValues = plotted.map((player) => player.xt_per_90 as number);
  const [xMin, xMax] = extent(xValues);
  const [yMin, yMax] = extent(yValues);
  const xMedian = median(xValues);
  const yMedian = median(yValues);
  const x = (value: number) =>
    PAD.left + ((value - xMin) / (xMax - xMin || 1)) * (WIDTH - PAD.left - PAD.right);
  const y = (value: number) =>
    PAD.top + (1 - (value - yMin) / (yMax - yMin || 1)) * (HEIGHT - PAD.top - PAD.bottom);
  const chosen = plotted.find((player) => player.id === active) ?? null;

  return (
    <div>
      <svg
        className="chart scatter"
        viewBox={`0 0 ${WIDTH} ${HEIGHT}`}
        role="img"
        aria-label="Chances created per 90 against expected threat added per 90"
      >
        <line className="axis" x1={x(xMedian)} y1={PAD.top} x2={x(xMedian)} y2={HEIGHT - PAD.bottom} />
        <line className="axis" x1={PAD.left} y1={y(yMedian)} x2={WIDTH - PAD.right} y2={y(yMedian)} />
        <text className="quadrant" x={PAD.left + 8} y={PAD.top + 16}>
          Hidden creators
        </text>
        <text className="quadrant" x={WIDTH - PAD.right - 8} y={HEIGHT - PAD.bottom - 12} textAnchor="end">
          Volume without danger
        </text>
        <text className="axis-title" x={WIDTH / 2} y={HEIGHT - 12} textAnchor="middle">
          Chances created per 90
        </text>
        <text className="axis-title" x={16} y={HEIGHT / 2} textAnchor="middle" transform={`rotate(-90 16 ${HEIGHT / 2})`}>
          xT added per 90
        </text>
        {plotted.map((player) => {
          const cx = x(player.chances_per_90 as number);
          const cy = y(player.xt_per_90 as number);
          const label = `${player.name}, ${player.team}. ${count(player.minutes)} minutes. ${num(player.chances_per_90)} chances created per 90, ${num(player.xt_per_90)} xT added.`;
          const mark = (
            <circle
              className={player.id === active ? "point active" : "point"}
              cx={cx}
              cy={cy}
              r={player.id === active ? 7 : 5}
            >
              <title>{label}</title>
            </circle>
          );
          const handlers = {
            onMouseEnter: () => setActive(player.id),
            onMouseLeave: () => setActive(null),
            onFocus: () => setActive(player.id),
            onBlur: () => setActive(null),
          };
          if (!player.profile) {
            return (
              <g key={player.id} {...handlers}>
                {mark}
              </g>
            );
          }
          return (
            <a key={player.id} href={`${BASE_PATH}/player/${sample}/${player.id}/`} {...handlers}>
              {mark}
            </a>
          );
        })}
      </svg>
      <p className="hover-readout" aria-live="polite">
        {chosen
          ? `${chosen.name}, ${chosen.team}. ${count(chosen.minutes)} minutes, ${count(chosen.primary_minutes)} in this group. ${num(chosen.chances_per_90)} chances created per 90, ${num(chosen.xt_per_90)} xT added, ${num(chosen.xa_per_90, 3)} xA.`
          : "Hover a point. Players with 1,500 minutes open a profile."}
      </p>
    </div>
  );
}

function extent(values: number[]): [number, number] {
  if (values.length === 0) return [0, 1];
  const min = Math.min(...values);
  const max = Math.max(...values);
  const pad = (max - min) * 0.08 || 0.05;
  return [min - pad, max + pad];
}

function median(values: number[]): number {
  if (values.length === 0) return 0;
  const sorted = [...values].sort((left, right) => left - right);
  const mid = Math.floor(sorted.length / 2);
  if (sorted.length % 2 === 0) return (sorted[mid - 1] + sorted[mid]) / 2;
  return sorted[mid];
}
