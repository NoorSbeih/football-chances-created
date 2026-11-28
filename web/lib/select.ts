import type { IntervalRow, PredictionRow, ReliabilityRow, Sample, TeamEffect } from "./types";

export function correlation(sample: Sample, group: string, metric: string): IntervalRow | undefined {
  return sample.correlations.find((row) => row.group_key === group && row.metric === metric);
}

export function reliability(sample: Sample, group: string, metric: string): ReliabilityRow | undefined {
  return sample.reliability.find((row) => row.group_key === group && row.metric === metric);
}

export function reliabilityForGroup(
  sample: Sample,
  group: string,
  metric: string,
): ReliabilityRow | undefined {
  return sample.reliability.find((row) => {
    if (row.metric !== metric) return false;
    if (row.group_key === group) return true;
    return row.merged_from.split(",").includes(group);
  });
}

export function prediction(
  sample: Sample,
  group: string,
  predictor: string,
  target: string,
): PredictionRow | undefined {
  return sample.prediction.find(
    (row) => row.group_key === group && row.predictor === predictor && row.target === target,
  );
}

export function teamEffect(sample: Sample, metric: string): TeamEffect | undefined {
  return sample.team_effects.find((row) => row.metric === metric);
}

export function highestShare(
  sample: Sample,
  key: "cross_share" | "low_quality_share" | "open_play_share",
): Sample["groups"][number] | undefined {
  const usable = sample.groups.filter((group) => group[key] !== null && group.chances > 0);
  usable.sort((left, right) => (right[key] ?? 0) - (left[key] ?? 0));
  return usable[0];
}

export function intervalsOverlap(left: IntervalRow | undefined, right: IntervalRow | undefined): boolean | null {
  if (!left || !right || left.ci_low === null || left.ci_high === null) return null;
  if (right.ci_low === null || right.ci_high === null) return null;
  return left.ci_low <= right.ci_high && right.ci_low <= left.ci_high;
}
