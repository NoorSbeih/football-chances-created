"""Season checks on raw tables. No SQL models yet.

Lineup ``from`` / ``to`` are broadcast clocks (``91:05`` means minute 91).
Event ``timestamp`` resets at each period. A spell with ``to`` empty runs to
the last event of the period it ends in, so stoppage time counts.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

import duckdb
import pandas as pd

from chances_created.config import database_path, load_position_groups


@dataclass(frozen=True)
class LinkCheck:
    key_passes: int
    shots_with_key_pass: int
    shots_missing_key_pass: int
    key_passes_missing_shot: int
    assisted_shot_mismatches: int
    penalty_links: int

    @property
    def one_to_one(self) -> bool:
        return (
            self.key_passes == self.shots_with_key_pass
            and self.shots_missing_key_pass == 0
            and self.key_passes_missing_shot == 0
            and self.assisted_shot_mismatches == 0
            and self.penalty_links == 0
        )


@dataclass(frozen=True)
class SeasonReport:
    matches: int
    events: int
    passes: int
    shots: int
    link: LinkCheck
    positions: tuple[tuple[str, float], ...]
    unmapped_positions: tuple[str, ...]
    spell_minutes: float
    on_pitch_minutes: float
    reordered_players: int


def connect(root) -> duckdb.DuckDBPyConnection:
    return duckdb.connect(str(database_path(root)))


def season_report(connection: duckdb.DuckDBPyConnection, competition_key: str) -> SeasonReport:
    matches, events, passes, shots = connection.execute(
        """
        SELECT
            (SELECT count(*) FROM raw.matches WHERE competition_key = ?),
            (SELECT count(*) FROM raw.events WHERE competition_key = ?),
            (
                SELECT count(*) FROM raw.events
                WHERE competition_key = ? AND type = 'Pass'
            ),
            (
                SELECT count(*) FROM raw.events
                WHERE competition_key = ? AND type = 'Shot'
            )
        """,
        [competition_key, competition_key, competition_key, competition_key],
    ).fetchone()
    link = key_pass_link(connection, competition_key)
    positions, spell_minutes, expected, reordered = position_minutes(connection, competition_key)
    known = {name for group in load_position_groups() for name in group.positions}
    unmapped = tuple(name for name, _minutes in positions if name not in known)
    return SeasonReport(
        matches=int(matches),
        events=int(events),
        passes=int(passes),
        shots=int(shots),
        link=link,
        positions=positions,
        unmapped_positions=unmapped,
        spell_minutes=spell_minutes,
        on_pitch_minutes=expected,
        reordered_players=reordered,
    )


def key_pass_link(connection: duckdb.DuckDBPyConnection, competition_key: str) -> LinkCheck:
    """Every key pass pairs with exactly one shot, and the ids point both ways.

    A key pass is ``pass_shot_assist`` or ``pass_goal_assist``. The shot stores
    that pass on ``shot_key_pass_id``. The pass stores the shot on
    ``pass_assisted_shot_id``. A penalty is not a key pass.
    """
    row = connection.execute(
        """
        WITH events AS (
            SELECT *
            FROM raw.events
            WHERE competition_key = ?
        ),
        key_passes AS (
            SELECT id, pass_assisted_shot_id
            FROM events
            WHERE type = 'Pass'
              AND (
                    COALESCE(TRY_CAST(pass_shot_assist AS BOOLEAN), FALSE)
                    OR COALESCE(TRY_CAST(pass_goal_assist AS BOOLEAN), FALSE)
                  )
        ),
        shots AS (
            SELECT id, shot_key_pass_id, shot_type
            FROM events
            WHERE type = 'Shot'
              AND shot_key_pass_id IS NOT NULL
        )
        SELECT
            (SELECT count(*) FROM key_passes),
            (SELECT count(*) FROM shots),
            (
                SELECT count(*) FROM shots AS shot
                WHERE (
                    SELECT count(*) FROM key_passes AS pass
                    WHERE pass.id = shot.shot_key_pass_id
                ) <> 1
            ),
            (
                SELECT count(*) FROM key_passes AS pass
                WHERE (
                    SELECT count(*) FROM shots AS shot
                    WHERE shot.shot_key_pass_id = pass.id
                ) <> 1
            ),
            (
                SELECT count(*)
                FROM key_passes AS pass
                JOIN shots AS shot ON shot.shot_key_pass_id = pass.id
                WHERE pass.pass_assisted_shot_id IS DISTINCT FROM shot.id
            ),
            (
                SELECT count(*)
                FROM key_passes AS pass
                JOIN shots AS shot ON shot.shot_key_pass_id = pass.id
                WHERE shot.shot_type = 'Penalty'
            )
        """,
        [competition_key],
    ).fetchone()
    return LinkCheck(*(int(value) for value in row))


def position_minutes(
    connection: duckdb.DuckDBPyConnection, competition_key: str
) -> tuple[tuple[tuple[str, float], ...], float, float, int]:
    events = connection.execute(
        """
        SELECT match_id, period, timestamp, minute, second, type
        FROM raw.events
        WHERE competition_key = ?
        """,
        [competition_key],
    ).df()
    lineups = connection.execute(
        """
        SELECT match_id, positions
        FROM raw.lineups
        WHERE competition_key = ?
        """,
        [competition_key],
    ).df()
    bounds = period_bounds(events)
    totals: dict[str, float] = {}
    spell_minutes = 0.0
    reordered = 0
    for row in lineups.itertuples(index=False):
        spells = json.loads(row.positions) if isinstance(row.positions, str) else row.positions
        if not spells:
            continue
        match_bounds = bounds.get(int(row.match_id))
        if not match_bounds:
            raise ValueError(f"match {row.match_id} has lineups and no events")
        intervals, was_reordered = ordered_intervals(spells, match_bounds)
        reordered += int(was_reordered)
        for position, start, end in intervals:
            seconds = end - start
            spell_minutes += seconds / 60
            totals[position] = totals.get(position, 0.0) + seconds / 60
    ordered = tuple(sorted(totals.items(), key=lambda item: (-item[1], item[0])))
    # Two teams, eleven on the pitch. Red cards make the spell total a little smaller.
    expected = 22 * sum(
        sum(end for _origin, end in periods.values()) / 60 for periods in bounds.values()
    )
    return ordered, spell_minutes, expected, reordered


def period_bounds(events: pd.DataFrame) -> dict[int, dict[int, tuple[float, float]]]:
    """match_id → period → (broadcast origin seconds, period length seconds)."""
    bounds: dict[int, dict[int, tuple[float, float]]] = {}
    if events.empty:
        return bounds
    frame = events.copy()
    frame = frame[frame["period"].notna() & (frame["period"] < 5)]
    frame["elapsed"] = frame["timestamp"].map(parse_clock)
    for match_id, match in frame.groupby("match_id"):
        periods: dict[int, tuple[float, float]] = {}
        for period, rows in match.groupby("period"):
            starts = rows[rows["type"] == "Half Start"]
            anchor = starts.iloc[0] if len(starts) else rows.loc[rows["elapsed"].idxmin()]
            origin = (
                float(anchor["minute"]) * 60 + float(anchor["second"]) - float(anchor["elapsed"])
            )
            periods[int(period)] = (origin, float(rows["elapsed"].max()))
        bounds[int(match_id)] = periods
    return bounds


def ordered_intervals(
    spells: list[dict], periods: dict[int, tuple[float, float]]
) -> tuple[list[tuple[str, float, float]], bool]:
    """Position spells as monotonic ``(position, start, end)`` seconds.

    A half-time tactical shift can be stored with the later period first,
    because 45:12 in the second half sorts before 47:40 of first-half
    stoppage if you only look at the minute. The position list is still the
    order they were played. Sort the clocks and keep that order.
    """
    points = [_start_monotonic(spells[0], periods)]
    points.extend(_end_monotonic(spell, periods) for spell in spells)
    repaired = any(points[index] > points[index + 1] + 1e-6 for index in range(len(points) - 1))
    if repaired:
        points = sorted(points)
    intervals: list[tuple[str, float, float]] = []
    for spell, start, end in zip(spells, points[:-1], points[1:], strict=True):
        if end + 1e-6 < start:
            raise ValueError("spell boundaries are still out of order after sorting")
        intervals.append((str(spell["position"]), start, max(end, start)))
    return intervals, repaired


def spell_seconds(spell: dict, periods: dict[int, tuple[float, float]]) -> float:
    """Playing seconds in one lineup spell, including stoppage."""
    from_period = int(spell["from_period"])
    from_elapsed = _elapsed(spell["from"], periods[from_period][0])
    end_period, end_elapsed = _spell_end(spell, periods, from_period)
    if end_period < from_period:
        raise ValueError(f"spell ends in period {end_period} before it starts in {from_period}")
    total = 0.0
    for period in range(from_period, end_period + 1):
        if period not in periods:
            raise ValueError(f"spell uses period {period}, which has no events")
        start = from_elapsed if period == from_period else 0.0
        end = end_elapsed if period == end_period else periods[period][1]
        if end < start:
            raise ValueError(f"spell clock goes backwards in period {period}: {start} to {end}")
        total += end - start
    return total


def parse_clock(value: object) -> float:
    text = str(value)
    parts = text.split(":")
    if len(parts) == 2:
        return int(parts[0]) * 60 + float(parts[1])
    if len(parts) == 3:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + float(parts[2])
    raise ValueError(f"unrecognised clock {value!r}")


def _spell_end(
    spell: dict, periods: dict[int, tuple[float, float]], from_period: int
) -> tuple[int, float]:
    to_clock = spell.get("to")
    to_period = spell.get("to_period")
    if to_clock is None or (isinstance(to_clock, float) and pd.isna(to_clock)):
        end_period = int(to_period) if to_period is not None else max(periods)
        return end_period, periods[end_period][1]
    end_period = (
        int(to_period)
        if to_period is not None
        else _period_for_clock(parse_clock(to_clock), periods, from_period)
    )
    return end_period, _elapsed(to_clock, periods[end_period][0])


def _period_for_clock(
    clock: float, periods: dict[int, tuple[float, float]], from_period: int
) -> int:
    candidates = [
        period
        for period, (origin, end) in periods.items()
        if period >= from_period and 0 <= clock - origin <= end + 1
    ]
    if not candidates:
        raise ValueError(f"clock {clock} does not fall in a period at or after {from_period}")
    return min(candidates)


def _elapsed(clock: object, origin: float) -> float:
    elapsed = parse_clock(clock) - origin
    if elapsed < -1:
        raise ValueError(f"clock {clock} is before the period origin {origin}")
    return max(0.0, elapsed)


def wide_midfield_profile(
    connection: duckdb.DuckDBPyConnection, competition_key: str
) -> pd.DataFrame:
    """Where passes start, for the positions Phase 1 has to group.

    Coordinates stay in the event frame. Shot x near 120 means that frame
    already attacks towards the goal the team is shooting at.
    """
    events = connection.execute(
        """
        SELECT match_id, period, timestamp, minute, second, type, player_id, location
        FROM raw.events
        WHERE competition_key = ?
          AND type IN ('Pass', 'Shot')
        """,
        [competition_key],
    ).df()
    lineups = connection.execute(
        """
        SELECT match_id, player_id, positions
        FROM raw.lineups
        WHERE competition_key = ?
        """,
        [competition_key],
    ).df()
    bounds = period_bounds(events)
    spells = _spell_index(lineups, bounds)
    rows: list[dict] = []
    for event in events.itertuples(index=False):
        location = _xy(event.location)
        if location is None or pd.isna(event.player_id):
            continue
        when = _monotonic(bounds.get(int(event.match_id), {}), int(event.period), event.timestamp)
        if when is None:
            continue
        position = _position_at(spells, int(event.match_id), int(event.player_id), when)
        if position is None:
            continue
        rows.append(
            {
                "type": event.type,
                "position": position,
                "x": location[0],
                "y": location[1],
            }
        )
    frame = pd.DataFrame(rows)
    if frame.empty:
        return frame
    passes = frame[frame["type"] == "Pass"]
    summary = (
        passes.groupby("position", as_index=False)
        .agg(
            passes=("x", "size"),
            median_x=("x", "median"),
            median_abs_y=("y", lambda values: (values - 40).abs().median()),
            wide_share=("y", lambda values: ((values <= 18) | (values >= 62)).mean()),
            final_third_share=("x", lambda values: (values >= 80).mean()),
        )
        .sort_values("position")
        .reset_index(drop=True)
    )
    shot_x = frame.loc[frame["type"] == "Shot", "x"]
    summary.attrs["shot_median_x"] = float(shot_x.median()) if len(shot_x) else None
    return summary


def _spell_index(
    lineups: pd.DataFrame, bounds: dict[int, dict[int, tuple[float, float]]]
) -> dict[tuple[int, int], list[tuple[float, float, str]]]:
    index: dict[tuple[int, int], list[tuple[float, float, str]]] = {}
    for row in lineups.itertuples(index=False):
        match_id = int(row.match_id)
        periods = bounds.get(match_id)
        if not periods:
            continue
        spells = json.loads(row.positions) if isinstance(row.positions, str) else row.positions
        if not spells:
            continue
        bucket = index.setdefault((match_id, int(row.player_id)), [])
        intervals, _reordered = ordered_intervals(spells, periods)
        bucket.extend((start, end, position) for position, start, end in intervals)
    return index


def _start_monotonic(spell: dict, periods: dict[int, tuple[float, float]]) -> float:
    from_period = int(spell["from_period"])
    elapsed = _elapsed(spell["from"], periods[from_period][0])
    return _monotonic_elapsed(periods, from_period, elapsed)


def _end_monotonic(spell: dict, periods: dict[int, tuple[float, float]]) -> float:
    from_period = int(spell["from_period"])
    end_period, end_elapsed = _spell_end(spell, periods, from_period)
    return _monotonic_elapsed(periods, end_period, end_elapsed)


def _position_at(
    spells: dict[tuple[int, int], list[tuple[float, float, str]]],
    match_id: int,
    player_id: int,
    when: float,
) -> str | None:
    matches = [
        (start, position)
        for start, end, position in spells.get((match_id, player_id), [])
        if start <= when <= end
    ]
    if not matches:
        return None
    return max(matches)[1]


def _monotonic(
    periods: dict[int, tuple[float, float]], period: int, timestamp: object
) -> float | None:
    if period not in periods:
        return None
    return _monotonic_elapsed(periods, period, parse_clock(timestamp))


def _monotonic_elapsed(
    periods: dict[int, tuple[float, float]], period: int, elapsed: float
) -> float:
    offset = sum(end for earlier, (_origin, end) in periods.items() if earlier < period)
    return offset + elapsed


def _xy(value: object) -> tuple[float, float] | None:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, str):
        parsed = json.loads(value)
    else:
        parsed = value
    if not isinstance(parsed, (list, tuple)) or len(parsed) < 2:
        return None
    return float(parsed[0]), float(parsed[1])
