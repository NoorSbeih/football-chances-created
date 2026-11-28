export function num(value: number | null | undefined, digits = 2): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "n/a";
  return value.toFixed(digits);
}

export function count(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "n/a";
  return Math.round(value).toLocaleString("en-GB");
}

export function pct(value: number | null | undefined): string {
  if (value === null || value === undefined || !Number.isFinite(value)) return "n/a";
  const points = value * 100;
  const digits = points > 0 && points < 1 ? 1 : 0;
  return `${points.toFixed(digits)}%`;
}

export function interval(low: number | null, high: number | null, digits = 2): string {
  return `${num(low, digits)} to ${num(high, digits)}`;
}

export function includesZero(low: number | null, high: number | null): boolean {
  return low !== null && high !== null && low <= 0 && high >= 0;
}

export function ordinal(value: number): string {
  const mod = value % 100;
  if (mod >= 11 && mod <= 13) return `${value}th`;
  switch (value % 10) {
    case 1:
      return `${value}st`;
    case 2:
      return `${value}nd`;
    case 3:
      return `${value}rd`;
    default:
      return `${value}th`;
  }
}

export function shareGap(openPlay: number | null): number | null {
  if (openPlay === null || !Number.isFinite(openPlay)) return null;
  return 1 - openPlay;
}
