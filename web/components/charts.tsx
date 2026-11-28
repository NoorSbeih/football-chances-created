import { num, ordinal } from "@/lib/format";

export type Mark = {
  label: string;
  value: number | null;
  low?: number | null;
  high?: number | null;
};

const WIDTH = 720;
const LABEL = 210;
const PAD_RIGHT = 16;

export function IntervalChart({ rows, floor = 0, ceiling = 1 }: { rows: Mark[]; floor?: number; ceiling?: number }) {
  const values = rows.flatMap((row) => [row.value, row.low, row.high]).filter(isNumber);
  const min = Math.min(floor, ...values, 0);
  const max = Math.max(ceiling, ...values, 0);
  const span = max - min || 1;
  const rowHeight = 36;
  const height = rows.length * rowHeight + 8;
  const x = (value: number) => LABEL + ((value - min) / span) * (WIDTH - LABEL - PAD_RIGHT);
  const zero = x(0);

  return (
    <svg className="chart" viewBox={`0 0 ${WIDTH} ${height}`} role="img">
      <line className="axis" x1={zero} y1={4} x2={zero} y2={height - 4} />
      {rows.map((row, index) => {
        const y = 8 + index * rowHeight;
        const mid = y + 12;
        return (
          <g key={row.label}>
            <text className="chart-label" x={0} y={mid + 4}>
              {row.label}
            </text>
            {isNumber(row.value) ? (
              <rect
                className="bar"
                x={Math.min(zero, x(row.value))}
                y={y + 4}
                width={Math.max(Math.abs(x(row.value) - zero), 1)}
                height={14}
              />
            ) : null}
            {isNumber(row.low) && isNumber(row.high) ? (
              <line className="whisker" x1={x(row.low)} y1={mid} x2={x(row.high)} y2={mid} />
            ) : null}
            {isNumber(row.value) ? <circle className="point" cx={x(row.value)} cy={mid} r={3.5} /> : null}
          </g>
        );
      })}
    </svg>
  );
}

export function PairChart({
  rows,
  primary,
  secondary,
}: {
  rows: { label: string; primary: number | null; secondary: number | null }[];
  primary: string;
  secondary: string;
}) {
  const rowHeight = 44;
  const height = rows.length * rowHeight + 28;
  const plot = WIDTH - LABEL - PAD_RIGHT;
  const x = (value: number) => LABEL + value * plot;

  return (
    <svg className="chart" viewBox={`0 0 ${WIDTH} ${height}`} role="img">
      <g className="legend">
        <rect className="bar" x={0} y={4} width={14} height={8} />
        <text className="chart-label" x={20} y={12}>
          {primary}
        </text>
        <rect className="bar secondary" x={220} y={4} width={14} height={8} />
        <text className="chart-label" x={240} y={12}>
          {secondary}
        </text>
      </g>
      {rows.map((row, index) => {
        const y = 28 + index * rowHeight;
        return (
          <g key={row.label}>
            <text className="chart-label" x={0} y={y + 18}>
              {row.label}
            </text>
            {isNumber(row.primary) ? (
              <rect className="bar" x={LABEL} y={y} width={Math.max(x(row.primary) - LABEL, 1)} height={10} />
            ) : null}
            {isNumber(row.secondary) ? (
              <rect
                className="bar secondary"
                x={LABEL}
                y={y + 14}
                width={Math.max(x(row.secondary) - LABEL, 1)}
                height={10}
              />
            ) : null}
          </g>
        );
      })}
    </svg>
  );
}

export function PercentBars({
  bars,
}: {
  bars: { key: string; label: string; detail: string; percentile: number | null; per_90: number | null }[];
}) {
  return (
    <ul className="percent-list">
      {bars.map((bar) => (
        <li key={bar.key}>
          <div>
            <strong>{bar.label}</strong>
            <span>{bar.detail}</span>
          </div>
          <div className="percent-track" aria-hidden="true">
            <div className="percent-fill" style={{ width: `${bar.percentile ?? 0}%` }} />
          </div>
          <span className="percent-value">
            {bar.percentile === null ? "n/a" : ordinal(bar.percentile)}
          </span>
          <span className="percent-rate">{num(bar.per_90)} per 90</span>
        </li>
      ))}
    </ul>
  );
}

function isNumber(value: number | null | undefined): value is number {
  return value !== null && value !== undefined && Number.isFinite(value);
}
