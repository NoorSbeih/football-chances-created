"""Line-breaking passes from the tournament freeze frames.

The page reads the JSON this writes. It does not recompute who was bypassed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import duckdb

from chances_created.config import (
    ROOT,
    database_path,
    get_competition,
    load_position_groups,
)

GROUP_ORDER = ("CB", "FB", "DM", "CM", "AM", "W", "ST")


@dataclass(frozen=True)
class FramesResult:
    path: Path
    text: str


def write_frames(root: Path = ROOT) -> FramesResult | None:
    path = database_path(root)
    if not path.exists():
        return None
    connection = duckdb.connect(str(path), read_only=True)
    try:
        if not _table_ready(connection):
            return None
        payload = _payload(connection)
    finally:
        connection.close()
    if payload is None:
        return None
    destination = root / "web" / "public" / "data" / "frames.json"
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
    pooled = payload["samples"][0]
    text = (
        f"frames: {pooled['framed_passes']} of {pooled['completed_passes']} completed passes "
        f"had a freeze frame, {pooled['line_breaking']} line-breaking, "
        f"{destination.relative_to(root).as_posix()}"
    )
    return FramesResult(destination, text)


def _table_ready(connection: duckdb.DuckDBPyConnection) -> bool:
    row = connection.execute(
        """
        SELECT count(*)
        FROM information_schema.tables
        WHERE table_schema = 'staging' AND table_name = 'pass_frames'
        """
    ).fetchone()
    return int(row[0]) > 0


def _payload(connection: duckdb.DuckDBPyConnection) -> dict | None:
    keys = [key for key in ("wc2022", "euro2020", "euro2024") if _has_frames(connection, key)]
    if not keys:
        return None
    labels = {group.key: group.label for group in load_position_groups() if not group.excluded}
    samples = [_sample(connection, "pooled", "Pooled tournaments", keys, labels)]
    samples.extend(
        _sample(connection, key, get_competition(key).name, (key,), labels) for key in keys
    )
    return {
        "line_break_defenders": _threshold(connection, "line_break_defenders"),
        "final_third_x": _threshold(connection, "final_third_x"),
        "samples": samples,
    }


def _has_frames(connection: duckdb.DuckDBPyConnection, key: str) -> bool:
    row = connection.execute(
        "SELECT count(*) FROM staging.pass_frame_coverage WHERE competition_key = ?",
        [key],
    ).fetchone()
    return int(row[0]) > 0


def _threshold(connection: duckdb.DuckDBPyConnection, column: str) -> int | float:
    row = connection.execute(f"SELECT {column} FROM staging.thresholds").fetchone()
    if column == "line_break_defenders":
        return int(row[0])
    return float(row[0])


def _sample(
    connection: duckdb.DuckDBPyConnection,
    key: str,
    name: str,
    competitions: tuple[str, ...] | list[str],
    labels: dict[str, str],
) -> dict:
    marks = ",".join("?" for _ in competitions)
    coverage = connection.execute(
        f"""
        SELECT
            coalesce(sum(completed_passes), 0),
            coalesce(sum(framed_passes), 0)
        FROM staging.pass_frame_coverage
        WHERE competition_key IN ({marks})
        """,
        list(competitions),
    ).fetchone()
    matches = connection.execute(
        f"""
        SELECT count(DISTINCT match_id)
        FROM staging.pass_frames
        WHERE competition_key IN ({marks})
        """,
        list(competitions),
    ).fetchone()
    unplaced = connection.execute(
        f"""
        SELECT count(*)
        FROM staging.pass_frames
        WHERE competition_key IN ({marks})
            AND NOT excluded
            AND group_key IS NULL
        """,
        list(competitions),
    ).fetchone()
    groups = [
        _group(connection, competitions, "overall", "All positions", marks),
    ]
    for group in GROUP_ORDER:
        row = _group(connection, competitions, group, labels.get(group, group), marks)
        if row["framed"]:
            groups.append(row)
    return {
        "key": key,
        "name": name,
        "matches": int(matches[0]),
        "completed_passes": int(coverage[0]),
        "framed_passes": int(coverage[1]),
        "unplaced": int(unplaced[0]),
        "line_breaking": groups[0]["line_breaking"],
        "groups": groups,
    }


def _group(
    connection: duckdb.DuckDBPyConnection,
    competitions: tuple[str, ...] | list[str],
    group: str,
    label: str,
    marks: str,
) -> dict:
    where = "NOT excluded AND group_key IS NOT NULL"
    params: list[object] = list(competitions)
    if group != "overall":
        where += " AND group_key = ?"
        params.append(group)
    row = connection.execute(
        f"""
        SELECT
            count(*) AS framed,
            count(*) FILTER (WHERE line_breaking) AS line_breaking,
            count(*) FILTER (WHERE line_breaking AND is_key_pass) AS line_breaking_key,
            count(*) FILTER (WHERE final_third AND NOT line_breaking) AS other_final_third,
            count(*) FILTER (WHERE final_third AND NOT line_breaking AND is_key_pass)
                AS other_final_third_key,
            median(receiver_space) FILTER (WHERE line_breaking) AS line_space,
            median(receiver_space) FILTER (WHERE final_third AND NOT line_breaking) AS other_space
        FROM staging.pass_frames
        WHERE competition_key IN ({marks})
            AND {where}
        """,
        params,
    ).fetchone()
    framed, breaking, breaking_key, other, other_key, line_space, other_space = row
    return {
        "key": group,
        "label": label,
        "framed": int(framed),
        "line_breaking": int(breaking),
        "line_breaking_key_passes": int(breaking_key),
        "line_breaking_rate": _rate(breaking_key, breaking),
        "other_final_third": int(other),
        "other_final_third_key_passes": int(other_key),
        "other_final_third_rate": _rate(other_key, other),
        "line_breaking_receiver_space": _round(line_space),
        "other_final_third_receiver_space": _round(other_space),
    }


def _rate(numerator: object, denominator: object) -> float | None:
    top = int(numerator or 0)
    bottom = int(denominator or 0)
    if bottom == 0:
        return None
    return round(top / bottom, 6)


def _round(value: object) -> float | None:
    if value is None:
        return None
    return round(float(value), 2)
