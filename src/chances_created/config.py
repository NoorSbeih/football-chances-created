"""Competition, position, and study config, plus on-disk paths."""

from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
COMPETITIONS_PATH = ROOT / "config" / "competitions.yaml"
POSITIONS_PATH = ROOT / "config" / "positions.yaml"
STUDY_PATH = ROOT / "config" / "study.yaml"


class ConfigError(Exception):
    """Raised when a config file is missing a key or has the wrong shape."""


@dataclass(frozen=True)
class Competition:
    key: str
    name: str
    competition_id: int
    season_id: int
    role: str
    frames: bool


@dataclass(frozen=True)
class PositionGroup:
    key: str
    label: str
    positions: tuple[str, ...]
    excluded: bool = False


@dataclass(frozen=True)
class Study:
    minutes_floor: int
    primary_share: float
    named_player_floor: int
    min_players_for_correlation: int
    low_quality_xg: float
    dead_ball_types: tuple[str, ...]
    progressive_remaining_share: float
    sca_actions_before_shot: int
    sca_count_carries: bool
    xt_grid_x: int
    xt_grid_y: int
    xt_pitch_length: int
    xt_pitch_width: int
    xt_convergence: float
    xt_failed_action_value: float
    xt_min_actions: int
    bootstrap_draws: int
    receiver_min_receptions: int
    line_break_defenders: int
    final_third_x: float


def _load(path: Path) -> dict:
    with path.open(encoding="utf-8") as handle:
        document = yaml.safe_load(handle) or {}
    if not isinstance(document, dict):
        raise ConfigError(f"{path.name} must be a mapping")
    return document


def _require_mapping(document: dict, key: str, path: Path) -> dict:
    value = document.get(key)
    if not isinstance(value, dict):
        raise ConfigError(f"{path.name} is missing a {key} mapping")
    return value


def get_competition(key: str, config_path: Path = COMPETITIONS_PATH) -> Competition:
    competitions = _require_mapping(_load(config_path), "competitions", config_path)
    raw = competitions.get(key)
    if not isinstance(raw, dict):
        known = ", ".join(sorted(competitions)) or "(none)"
        raise ConfigError(f"Unknown competition {key!r}. Known keys: {known}")
    competition_id = raw.get("competition_id")
    season_id = raw.get("season_id")
    if competition_id is None or season_id is None:
        raise ConfigError(f"Competition {key!r} is missing competition_id or season_id")
    return Competition(
        key=key,
        name=str(raw.get("name") or key),
        competition_id=int(competition_id),
        season_id=int(season_id),
        role=str(raw.get("role") or ""),
        frames=bool(raw.get("frames")),
    )


def competition_keys(config_path: Path = COMPETITIONS_PATH) -> tuple[str, ...]:
    competitions = _require_mapping(_load(config_path), "competitions", config_path)
    return tuple(competitions)


def load_position_groups(config_path: Path = POSITIONS_PATH) -> tuple[PositionGroup, ...]:
    groups = _require_mapping(_load(config_path), "groups", config_path)
    loaded: list[PositionGroup] = []
    seen: set[str] = set()
    for key, raw in groups.items():
        if not isinstance(raw, dict):
            raise ConfigError(f"Position group {key!r} must be a mapping")
        positions = raw.get("positions")
        if not isinstance(positions, list) or not positions:
            raise ConfigError(f"Position group {key!r} needs a positions list")
        names = tuple(str(name) for name in positions)
        overlap = seen.intersection(names)
        if overlap:
            raise ConfigError(f"Position names mapped twice: {', '.join(sorted(overlap))}")
        seen.update(names)
        loaded.append(
            PositionGroup(
                key=str(key),
                label=str(raw.get("label") or key),
                positions=names,
                excluded=bool(raw.get("excluded")),
            )
        )
    return tuple(loaded)


def position_group_for(name: str, groups: tuple[PositionGroup, ...] | None = None) -> PositionGroup:
    chosen = groups if groups is not None else load_position_groups()
    for group in chosen:
        if name in group.positions:
            return group
    known = ", ".join(position for group in chosen for position in group.positions)
    raise ConfigError(f"Unknown position {name!r}. Known names: {known}")


def load_study(config_path: Path = STUDY_PATH) -> Study:
    document = _load(config_path)
    minutes = _require_mapping(document, "minutes", config_path)
    position = _require_mapping(document, "position", config_path)
    key_pass = _require_mapping(document, "key_pass", config_path)
    progressive = _require_mapping(document, "progressive", config_path)
    sca = _require_mapping(document, "sca", config_path)
    xt = _require_mapping(document, "xt", config_path)
    analysis = _require_mapping(document, "analysis", config_path)
    receiver = _require_mapping(document, "receiver", config_path)
    frames = _require_mapping(document, "frames", config_path)
    dead_ball = key_pass.get("dead_ball_types")
    if not isinstance(dead_ball, list) or not dead_ball:
        raise ConfigError("study.yaml key_pass.dead_ball_types must be a list")
    return Study(
        minutes_floor=int(minutes["floor"]),
        primary_share=float(minutes["primary_share"]),
        named_player_floor=int(minutes["named_player_floor"]),
        min_players_for_correlation=int(position["min_players_for_own_correlation"]),
        low_quality_xg=float(key_pass["low_quality_xg"]),
        dead_ball_types=tuple(str(item) for item in dead_ball),
        progressive_remaining_share=float(progressive["remaining_distance_share"]),
        sca_actions_before_shot=int(sca["actions_before_shot"]),
        sca_count_carries=bool(sca["count_carries"]),
        xt_grid_x=int(xt["grid_x"]),
        xt_grid_y=int(xt["grid_y"]),
        xt_pitch_length=int(xt["pitch_length"]),
        xt_pitch_width=int(xt["pitch_width"]),
        xt_convergence=float(xt["convergence"]),
        xt_failed_action_value=float(xt["failed_action_value"]),
        xt_min_actions=int(xt["min_actions"]),
        bootstrap_draws=int(analysis["bootstrap_draws"]),
        receiver_min_receptions=int(receiver["min_receptions"]),
        line_break_defenders=int(frames["defenders_bypassed"]),
        final_third_x=float(frames["final_third_x"]),
    )


def raw_dir(root: Path, competition_key: str) -> Path:
    return root / "data" / "raw" / competition_key


def matches_path(root: Path, competition_key: str) -> Path:
    return raw_dir(root, competition_key) / "matches.parquet"


def events_dir(root: Path, competition_key: str) -> Path:
    return raw_dir(root, competition_key) / "events"


def lineups_dir(root: Path, competition_key: str) -> Path:
    return raw_dir(root, competition_key) / "lineups"


def frames_dir(root: Path, competition_key: str) -> Path:
    return raw_dir(root, competition_key) / "frames"


def database_path(root: Path) -> Path:
    return root / "data" / "chances_created.duckdb"
