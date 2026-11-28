export type IntervalRow = {
  group_key: string;
  merged_from: string;
  metric: string;
  rho: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
};

export type ReliabilityRow = {
  group_key: string;
  merged_from: string;
  metric: string;
  split_r: number | null;
  spearman_brown: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
};

export type PredictionRow = {
  group_key: string;
  merged_from: string;
  predictor: string;
  target: string;
  rho: number | null;
  ci_low: number | null;
  ci_high: number | null;
  n: number;
};

export type TeamEffect = {
  metric: string;
  eta_squared: number | null;
  icc: number | null;
  n_players: number;
  n_teams: number;
};

export type RankShift = {
  group_key: string;
  kind: string;
  player_id: number;
  player_name: string;
  team_name: string;
  minutes: number | null;
  chances_per_90: number | null;
  xa_per_90: number | null;
  xt_per_90: number | null;
  named: boolean;
};

export type ReceiverBand = {
  band: string;
  receivers: number;
  passes: number;
  key_pass_rate: number | null;
  shot_rate: number | null;
};

export type GroupSummary = {
  key: string;
  label: string;
  players: number;
  chart_players: number;
  chances: number;
  dead_ball_share: number | null;
  cross_share: number | null;
  low_quality_share: number | null;
  open_play_share: number | null;
  median_xa: number | null;
};

export type Sample = {
  key: string;
  name: string;
  role: string;
  players_in_study: number;
  mixed: number;
  groups: GroupSummary[];
  correlations: IntervalRow[];
  reliability: ReliabilityRow[];
  prediction: PredictionRow[];
  team_effects: TeamEffect[];
  rank_shifts: RankShift[];
  receiver: {
    rho: number | null;
    ci_low: number | null;
    ci_high: number | null;
    n_passes: number;
    n_receivers: number;
    bands: ReceiverBand[];
  };
};

export type Thresholds = {
  minutes_floor: number;
  primary_share: number;
  named_player_floor: number;
  min_players: number;
  low_quality_xg: number;
  dead_ball_types: string[];
  progressive_remaining_share: number;
  sca_actions: number;
  sca_count_carries: boolean;
  xt_grid_x: number;
  xt_grid_y: number;
  xt_pitch_length: number;
  xt_pitch_width: number;
  xt_convergence: number;
  xt_failed_action_value: number;
  xt_min_actions: number;
  bootstrap_draws: number;
  receiver_min_receptions: number;
};

export type StudyFile = {
  thresholds: Thresholds;
  samples: Record<string, Sample>;
};

export type PlayerPoint = {
  id: number;
  name: string;
  team: string;
  minutes: number | null;
  primary_minutes: number | null;
  chances_per_90: number | null;
  xt_per_90: number | null;
  xa_per_90: number | null;
  profile: boolean;
};

export type Composition = {
  players: number;
  chances: number;
  dead_ball_share: number | null;
  cross_share: number | null;
  low_quality_share: number | null;
  open_play_share: number | null;
  median_xa: number | null;
};

export type PositionFile = {
  sample: string;
  sample_name: string;
  group: string;
  label: string;
  players: PlayerPoint[];
  composition: Composition | null;
};

export type ProfileBar = {
  key: string;
  label: string;
  detail: string;
  per_90: number | null;
  percentile: number | null;
};

export type Profile = {
  sample: string;
  sample_name: string;
  id: number;
  name: string;
  team: string;
  minutes: number | null;
  primary_minutes: number | null;
  group: string;
  group_label: string;
  peers: number;
  bars: ProfileBar[];
};

export type FrameGroup = {
  key: string;
  label: string;
  framed: number;
  line_breaking: number;
  line_breaking_key_passes: number;
  line_breaking_rate: number | null;
  other_final_third: number;
  other_final_third_key_passes: number;
  other_final_third_rate: number | null;
  line_breaking_receiver_space: number | null;
  other_final_third_receiver_space: number | null;
};

export type FrameSample = {
  key: string;
  name: string;
  matches: number;
  completed_passes: number;
  framed_passes: number;
  unplaced: number;
  line_breaking: number;
  groups: FrameGroup[];
};

export type FramesFile = {
  line_break_defenders: number;
  final_third_x: number;
  samples: FrameSample[];
};

export type GridCell = {
  x: number;
  y: number;
  xt: number;
  actions: number;
};

export type GridSurface = {
  defensive: number;
  middle: number;
  final: number;
  centre: number;
  wings: number;
  cells_over_ten_percent: number;
  cells_compared: number;
  largest_gap: number | null;
  rises: boolean;
  centre_higher: boolean;
  within_ten_percent: boolean;
};

export type GridFile = {
  competition: string;
  grid_x: number;
  grid_y: number;
  pitch_length: number;
  pitch_width: number;
  converged: boolean;
  iterations: number;
  surface?: GridSurface;
  cells: GridCell[];
};
