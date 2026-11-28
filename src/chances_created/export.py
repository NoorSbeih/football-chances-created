"""Write the marts the site reads.

The pages present these numbers. They do not recompute the correlations,
the reliability, or the team effects. A player profile is written only when
the player has the named-player minutes and a single position group.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from chances_created.config import (
    ROOT,
    database_path,
    get_competition,
    load_position_groups,
    load_study,
)

GROUP_ORDER = ("CB", "FB", "DM", "CM", "AM", "W", "ST")
REQUIRED_TABLES = (
    "player_season",
    "position_summary",
    "correlations",
    "reliability",
    "prediction",
    "team_effects",
)
OPTIONAL_TABLES = ("rank_shifts", "receiver_bands", "receiver_link")
PROFILE_BARS = (
    ("xg_buildup", "Build-up", "xGBuildup per 90", "primary_xg_buildup_per_90"),
    (
        "progressive_passes",
        "Progression",
        "Progressive passes per 90",
        "primary_progressive_per_90",
    ),
    ("box_entries", "Entry", "Box entries per 90", "primary_box_entries_per_90"),
    ("chances_created", "Final pass", "Chances created per 90", "primary_chances_per_90"),
)


class ExportError(Exception):
    """Raised when the warehouse is missing the tables the site needs."""


@dataclass(frozen=True)
class ExportResult:
    study_path: Path
    position_count: int
    player_count: int
    text: str


def export_competition(competition_key: str, root: Path = ROOT) -> ExportResult:
    spec = get_competition(competition_key)
    study = load_study()
    path = database_path(root)
    if not path.exists():
        raise ExportError(
            f"No warehouse at {path.relative_to(root)}. "
            f"Run chances-created build --competition {competition_key} first."
        )
    labels = {group.key: group.label for group in load_position_groups() if not group.excluded}
    connection = duckdb.connect(str(path), read_only=True)
    try:
        players = _read(connection, "player_season", competition_key, required=True)
        summary = _read(connection, "position_summary", competition_key, required=True)
        correlations = _read(connection, "correlations", competition_key, required=True)
        reliability = _read(connection, "reliability", competition_key, required=True)
        prediction = _read(connection, "prediction", competition_key, required=True)
        team_effects = _read(connection, "team_effects", competition_key, required=True)
        shifts = _read(connection, "rank_shifts", competition_key, required=False)
        bands = _read(connection, "receiver_bands", competition_key, required=False)
        link = _read(connection, "receiver_link", competition_key, required=False)
    finally:
        connection.close()

    if players.empty:
        raise ExportError(f"No player-season rows for {competition_key}.")

    data_root = root / "web" / "public" / "data"
    sample, position_payloads, profiles = _sample(
        spec.key,
        spec.name,
        spec.role,
        labels,
        players,
        summary,
        correlations,
        reliability,
        prediction,
        team_effects,
        shifts,
        bands,
        link,
        named_floor=study.named_player_floor,
    )
    study_path = _write_study(data_root / "study.json", study, sample)
    position_count = _write_positions(data_root / "positions" / spec.key, position_payloads)
    player_count = _write_players(data_root / "players" / spec.key, profiles)
    text = (
        f"export: {position_count} position files, {player_count} player profiles, "
        f"{study_path.relative_to(root).as_posix()}"
    )
    return ExportResult(study_path, position_count, player_count, text)


def _sample(
    key: str,
    name: str,
    role: str,
    labels: dict[str, str],
    players: pd.DataFrame,
    summary: pd.DataFrame,
    correlations: pd.DataFrame,
    reliability: pd.DataFrame,
    prediction: pd.DataFrame,
    team_effects: pd.DataFrame,
    shifts: pd.DataFrame,
    bands: pd.DataFrame,
    link: pd.DataFrame,
    *,
    named_floor: int,
) -> tuple[dict, list[dict], list[dict]]:
    in_study = players[players["in_study"].map(bool)]
    positioned = in_study[in_study["primary_group"] != "mixed"].copy()
    summary_by_group = {str(row.group_key): row for row in summary.itertuples(index=False)}
    position_payloads: list[dict] = []
    profiles: list[dict] = []
    for group in GROUP_ORDER:
        part = positioned[positioned["primary_group"] == group]
        if part.empty and group not in summary_by_group:
            continue
        percentiles = {
            column: part[column].rank(method="average", pct=True)
            for _, _, _, column in PROFILE_BARS
        }
        points = []
        for index, record in part.sort_values(["player_id"]).iterrows():
            profile = float(record.minutes) >= named_floor
            point = {
                "id": int(record.player_id),
                "name": _text(record.player_name),
                "team": _text(record.team_name),
                "minutes": _round(record.minutes, 1),
                "primary_minutes": _round(record.primary_minutes, 1),
                "chances_per_90": _scalar(record.primary_chances_per_90),
                "xt_per_90": _scalar(record.primary_xt_per_90),
                "xa_per_90": _scalar(record.primary_xa_per_90),
                "profile": profile,
            }
            points.append(point)
            if not profile:
                continue
            bars = []
            for bar_key, label, detail, column in PROFILE_BARS:
                share = percentiles[column].loc[index]
                bars.append(
                    {
                        "key": bar_key,
                        "label": label,
                        "detail": detail,
                        "per_90": _scalar(record[column]),
                        "percentile": None if pd.isna(share) else int(round(float(share) * 100)),
                    }
                )
            profiles.append(
                {
                    "sample": key,
                    "sample_name": name,
                    "id": point["id"],
                    "name": point["name"],
                    "team": point["team"],
                    "minutes": point["minutes"],
                    "primary_minutes": point["primary_minutes"],
                    "group": group,
                    "group_label": labels.get(group, group),
                    "peers": int(len(part)),
                    "bars": bars,
                }
            )
        rolled = summary_by_group.get(group)
        composition = None
        if rolled is not None:
            composition = {
                "players": _count(rolled.players),
                "chances": _count(rolled.chances),
                "dead_ball_share": _scalar(rolled.dead_ball_share),
                "cross_share": _scalar(rolled.cross_share),
                "low_quality_share": _scalar(rolled.low_quality_share),
                "open_play_share": _scalar(rolled.open_play_share),
                "median_xa": _scalar(rolled.median_chance_xa),
            }
        position_payloads.append(
            {
                "sample": key,
                "sample_name": name,
                "group": group,
                "label": labels.get(group, group),
                "players": points,
                "composition": composition,
            }
        )

    groups = []
    for payload in position_payloads:
        composition = payload["composition"] or {}
        groups.append(
            {
                "key": payload["group"],
                "label": payload["label"],
                "players": composition.get("players", len(payload["players"])),
                "chart_players": len(payload["players"]),
                "chances": composition.get("chances", 0),
                "dead_ball_share": composition.get("dead_ball_share"),
                "cross_share": composition.get("cross_share"),
                "low_quality_share": composition.get("low_quality_share"),
                "open_play_share": composition.get("open_play_share"),
                "median_xa": composition.get("median_xa"),
            }
        )
    receiver = _receiver(link, bands)
    sample = {
        "key": key,
        "name": name,
        "role": role,
        "players_in_study": int(len(in_study)),
        "mixed": int((in_study["primary_group"] == "mixed").sum()),
        "groups": groups,
        "correlations": _intervals(correlations),
        "reliability": _reliability(reliability),
        "prediction": _prediction(prediction),
        "team_effects": _teams(team_effects),
        "rank_shifts": _shifts(shifts),
        "receiver": receiver,
    }
    return sample, position_payloads, profiles


def _intervals(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for record in frame.itertuples(index=False):
        rows.append(
            {
                "group_key": str(record.group_key),
                "merged_from": _text(getattr(record, "merged_from", "")),
                "metric": str(record.metric),
                "rho": _scalar(record.rho),
                "ci_low": _scalar(record.ci_low),
                "ci_high": _scalar(record.ci_high),
                "n": _count(record.n),
            }
        )
    return sorted(rows, key=lambda row: (_group_sort(row["group_key"]), row["metric"]))


def _reliability(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for record in frame.itertuples(index=False):
        rows.append(
            {
                "group_key": str(record.group_key),
                "merged_from": _text(getattr(record, "merged_from", "")),
                "metric": str(record.metric),
                "split_r": _scalar(record.split_r),
                "spearman_brown": _scalar(record.spearman_brown),
                "ci_low": _scalar(record.ci_low),
                "ci_high": _scalar(record.ci_high),
                "n": _count(record.n),
            }
        )
    return sorted(rows, key=lambda row: (_group_sort(row["group_key"]), row["metric"]))


def _prediction(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for record in frame.itertuples(index=False):
        rows.append(
            {
                "group_key": str(record.group_key),
                "merged_from": _text(getattr(record, "merged_from", "")),
                "predictor": str(record.predictor),
                "target": str(record.target),
                "rho": _scalar(record.rho),
                "ci_low": _scalar(record.ci_low),
                "ci_high": _scalar(record.ci_high),
                "n": _count(record.n),
            }
        )
    return sorted(
        rows,
        key=lambda row: (_group_sort(row["group_key"]), row["target"], row["predictor"]),
    )


def _teams(frame: pd.DataFrame) -> list[dict]:
    rows = []
    for record in frame.itertuples(index=False):
        rows.append(
            {
                "metric": str(record.metric),
                "eta_squared": _scalar(record.eta_squared),
                "icc": _scalar(record.icc),
                "n_players": _count(record.n_players),
                "n_teams": _count(record.n_teams),
            }
        )
    return sorted(rows, key=lambda row: row["metric"])


def _shifts(frame: pd.DataFrame) -> list[dict]:
    if frame.empty:
        return []
    rows = []
    for record in frame.itertuples(index=False):
        rows.append(
            {
                "group_key": str(record.group_key),
                "kind": str(record.kind),
                "player_id": int(record.player_id),
                "player_name": _text(record.player_name),
                "team_name": _text(record.team_name),
                "minutes": _round(record.minutes, 1),
                "chances_per_90": _scalar(record.chances_per_90),
                "xa_per_90": _scalar(record.xa_per_90),
                "xt_per_90": _scalar(record.xt_per_90),
                "named": bool(record.named),
            }
        )
    return sorted(rows, key=lambda row: (row["group_key"], row["kind"], row["player_id"]))


def _receiver(link: pd.DataFrame, bands: pd.DataFrame) -> dict:
    if link.empty:
        header = {
            "rho": None,
            "ci_low": None,
            "ci_high": None,
            "n_passes": 0,
            "n_receivers": 0,
        }
    else:
        record = link.iloc[0]
        header = {
            "rho": _scalar(record.rho),
            "ci_low": _scalar(record.ci_low),
            "ci_high": _scalar(record.ci_high),
            "n_passes": _count(record.n_passes),
            "n_receivers": _count(record.n_receivers),
        }
    order = {"low": 0, "middle": 1, "high": 2}
    band_rows = []
    if not bands.empty:
        for record in bands.itertuples(index=False):
            band_rows.append(
                {
                    "band": str(record.band),
                    "receivers": _count(record.receivers),
                    "passes": _count(record.passes),
                    "key_pass_rate": _scalar(record.key_pass_rate),
                    "shot_rate": _scalar(record.shot_rate),
                }
            )
    band_rows.sort(key=lambda row: order.get(row["band"], 9))
    header["bands"] = band_rows
    return header


def _write_study(path: Path, study, sample: dict) -> Path:
    if path.exists():
        document = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(document, dict):
            raise ExportError(f"{path} is not a JSON object")
    else:
        document = {}
    samples = document.get("samples")
    if not isinstance(samples, dict):
        samples = {}
    samples[sample["key"]] = sample
    document = {
        "thresholds": {
            "minutes_floor": study.minutes_floor,
            "primary_share": study.primary_share,
            "named_player_floor": study.named_player_floor,
            "min_players": study.min_players_for_correlation,
            "low_quality_xg": study.low_quality_xg,
            "dead_ball_types": list(study.dead_ball_types),
            "progressive_remaining_share": study.progressive_remaining_share,
            "sca_actions": study.sca_actions_before_shot,
            "sca_count_carries": study.sca_count_carries,
            "xt_grid_x": study.xt_grid_x,
            "xt_grid_y": study.xt_grid_y,
            "xt_pitch_length": study.xt_pitch_length,
            "xt_pitch_width": study.xt_pitch_width,
            "xt_convergence": study.xt_convergence,
            "xt_failed_action_value": study.xt_failed_action_value,
            "xt_min_actions": study.xt_min_actions,
            "bootstrap_draws": study.bootstrap_draws,
            "receiver_min_receptions": study.receiver_min_receptions,
        },
        "samples": samples,
    }
    _dump(path, document)
    return path


def _write_positions(directory: Path, payloads: list[dict]) -> int:
    directory.mkdir(parents=True, exist_ok=True)
    keep = set()
    for payload in payloads:
        name = f"{payload['group']}.json"
        keep.add(name)
        _dump(directory / name, payload)
    for path in directory.glob("*.json"):
        if path.name not in keep:
            path.unlink()
    return len(payloads)


def _write_players(directory: Path, profiles: list[dict]) -> int:
    directory.mkdir(parents=True, exist_ok=True)
    keep = set()
    for profile in profiles:
        name = f"{profile['id']}.json"
        keep.add(name)
        _dump(directory / name, profile)
    for path in directory.glob("*.json"):
        if path.name not in keep:
            path.unlink()
    return len(profiles)


def _read(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    competition_key: str,
    *,
    required: bool,
) -> pd.DataFrame:
    if table not in REQUIRED_TABLES and table not in OPTIONAL_TABLES:
        raise ExportError(f"Unexpected table {table}")
    exists = connection.execute(
        """
        SELECT count(*)
        FROM information_schema.tables
        WHERE table_schema = 'marts' AND table_name = ?
        """,
        [table],
    ).fetchone()
    if not exists or not exists[0]:
        if required:
            raise ExportError(
                f"marts.{table} is missing. "
                f"Run chances-created build --competition {competition_key} first."
            )
        return pd.DataFrame()
    return connection.execute(
        f"SELECT * FROM marts.{table} WHERE competition_key = ?",
        [competition_key],
    ).fetchdf()


def _dump(path: Path, payload: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def _group_sort(group_key: str) -> tuple[int, int]:
    if group_key == "overall":
        return (0, 0)
    head = group_key.split("+", 1)[0]
    try:
        return (1, GROUP_ORDER.index(head))
    except ValueError:
        return (2, 0)


def _scalar(value: object) -> float | None:
    if value is None or value is pd.NA:
        return None
    try:
        if pd.isna(value):
            return None
    except TypeError:
        pass
    number = float(value)  # type: ignore[arg-type]
    if not np.isfinite(number):
        return None
    return round(number, 6)


def _round(value: object, digits: int) -> float | None:
    number = _scalar(value)
    if number is None:
        return None
    return round(number, digits)


def _count(value: object) -> int:
    if value is None or value is pd.NA:
        return 0
    try:
        if pd.isna(value):
            return 0
    except TypeError:
        pass
    return int(value)


def _text(value: object) -> str:
    if value is None or value is pd.NA:
        return ""
    try:
        if pd.isna(value):
            return ""
    except TypeError:
        pass
    return str(value)
