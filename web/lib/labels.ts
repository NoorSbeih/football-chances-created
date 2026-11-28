const GROUP_LABELS: Record<string, string> = {
  CB: "Centre-backs",
  FB: "Fullbacks",
  DM: "Defensive midfielders",
  CM: "Central midfielders",
  AM: "Attacking midfielders",
  W: "Wingers",
  ST: "Strikers",
  mixed: "Mixed",
  overall: "All positions",
};

export const METRIC_LABELS: Record<string, string> = {
  xa: "xA",
  sca: "Shot-creating actions",
  xt_added: "xT added",
  xg_chain: "xGChain",
  xg_buildup: "xGBuildup",
  progressive_passes: "Progressive passes",
  box_entries: "Box entries",
  chances_created: "Chances created",
  assists: "Assists",
  adjusted_chances: "Chances created ÷ team shots per possession",
};

export const COVERAGE_ORDER = [
  "sca",
  "xa",
  "box_entries",
  "xt_added",
  "progressive_passes",
  "xg_chain",
  "xg_buildup",
] as const;

export const TEAM_CHART = [
  "chances_created",
  "xa",
  "xg_chain",
  "xg_buildup",
  "adjusted_chances",
] as const;

export function groupLabel(key: string): string {
  if (GROUP_LABELS[key]) return GROUP_LABELS[key];
  if (!key.includes("+")) return key;
  const parts = key.split("+").map((part) => GROUP_LABELS[part] ?? part);
  if (parts.length === 2) return `${parts[0]} and ${lower(parts[1])}`;
  const head = parts
    .slice(0, -1)
    .map((part, index) => (index === 0 ? part : lower(part)))
    .join(", ");
  return `${head}, and ${lower(parts[parts.length - 1])}`;
}

export function groupShort(key: string): string {
  if (!key.includes("+")) return groupLabel(key);
  return key.split("+").join(" + ");
}

export function metricLabel(key: string): string {
  return METRIC_LABELS[key] ?? key;
}

function lower(label: string): string {
  return label.charAt(0).toLowerCase() + label.slice(1);
}
