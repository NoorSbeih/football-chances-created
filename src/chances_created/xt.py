"""Fit and apply expected threat.

Karun Singh's grid. Each cell holds the chance the next action is a shot, the
chance it is a completed pass or carry, where those moves go, and the average
xG of a shot from there. A failed pass is the rest of the probability and is
worth nothing, which is what pulls the defensive third down. Iterate

    xT = P(shot)·xG + P(move)·Σ T·xT

using the previous grid on the right-hand side, until the largest change is
below the configured convergence. A completed pass or carry adds the difference
between the end cell and the start cell. A failed action adds the configured
value, which is 0, and is not stored.

The grid applied to a match is the one fitted on the other half of the season.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd

from chances_created.config import ROOT, database_path, load_study

MAX_ITERATIONS = 10_000
OTHER_FOLD = {"first": "second", "second": "first"}
AGREEMENT = 0.10


@dataclass
class XTGrid:
    grid_x: int
    grid_y: int
    pitch_length: float
    pitch_width: float
    failed_action_value: float
    xt: np.ndarray
    shots: np.ndarray
    moves: np.ndarray
    failed: np.ndarray
    iterations: int
    converged: bool


@dataclass(frozen=True)
class SurfaceReport:
    converged: bool
    rises: bool
    centre_higher: bool
    within_ten_percent: bool
    text: str
    summary: dict


def cell_index(
    x: np.ndarray,
    y: np.ndarray,
    *,
    grid_x: int,
    grid_y: int,
    pitch_length: float,
    pitch_width: float,
) -> tuple[np.ndarray, np.ndarray]:
    """Column x runs toward the goal. Row y = 0 is the near touchline."""
    x_index = np.floor(np.asarray(x, dtype=np.float64) / pitch_length * grid_x)
    y_index = np.floor(np.asarray(y, dtype=np.float64) / pitch_width * grid_y)
    return (
        np.clip(x_index, 0, grid_x - 1).astype(np.int64),
        np.clip(y_index, 0, grid_y - 1).astype(np.int64),
    )


def fit_xt(
    move_xy: np.ndarray,
    shot_xyg: np.ndarray,
    *,
    grid_x: int,
    grid_y: int,
    pitch_length: float,
    pitch_width: float,
    convergence: float,
    fail_xy: np.ndarray | None = None,
    failed_action_value: float = 0.0,
) -> XTGrid:
    """move_xy is (n, 4): start x, start y, end x, end y. shot_xyg is (m, 3).

    fail_xy is (k, 2), the start of each failed pass. Those attempts stay in
    the denominator and add nothing to the value.
    """
    bounds = {
        "grid_x": grid_x,
        "grid_y": grid_y,
        "pitch_length": pitch_length,
        "pitch_width": pitch_width,
    }
    failures = np.zeros((0, 2), dtype=np.float64) if fail_xy is None else fail_xy
    moves = np.zeros((grid_x, grid_y), dtype=np.float64)
    shots = np.zeros((grid_x, grid_y), dtype=np.float64)
    failed = np.zeros((grid_x, grid_y), dtype=np.float64)
    shot_xg = np.zeros((grid_x, grid_y), dtype=np.float64)
    cells = grid_x * grid_y
    transitions = np.zeros((cells, cells), dtype=np.float64)

    if len(move_xy):
        start_x, start_y = cell_index(move_xy[:, 0], move_xy[:, 1], **bounds)
        end_x, end_y = cell_index(move_xy[:, 2], move_xy[:, 3], **bounds)
        np.add.at(moves, (start_x, start_y), 1)
        np.add.at(transitions, (start_x * grid_y + start_y, end_x * grid_y + end_y), 1)
    if len(shot_xyg):
        shot_x, shot_y = cell_index(shot_xyg[:, 0], shot_xyg[:, 1], **bounds)
        np.add.at(shots, (shot_x, shot_y), 1)
        np.add.at(shot_xg, (shot_x, shot_y), shot_xyg[:, 2])
    if len(failures):
        fail_x, fail_y = cell_index(failures[:, 0], failures[:, 1], **bounds)
        np.add.at(failed, (fail_x, fail_y), 1)

    actions = moves + shots + failed
    shot_probability = np.divide(shots, actions, out=np.zeros_like(actions), where=actions > 0)
    move_probability = np.divide(moves, actions, out=np.zeros_like(actions), where=actions > 0)
    mean_xg = np.divide(shot_xg, shots, out=np.zeros_like(shots), where=shots > 0)
    leaving = transitions.sum(axis=1, keepdims=True)
    transition = np.divide(transitions, leaving, out=np.zeros_like(transitions), where=leaving > 0)

    shot_term = (shot_probability * mean_xg).ravel()
    move_term = move_probability.ravel()
    values = np.zeros(cells, dtype=np.float64)
    converged = False
    iterations = 0
    for iterations in range(1, MAX_ITERATIONS + 1):
        updated = shot_term + move_term * (transition @ values)
        if np.max(np.abs(updated - values)) < convergence:
            values = updated
            converged = True
            break
        values = updated
    return XTGrid(
        grid_x=grid_x,
        grid_y=grid_y,
        pitch_length=pitch_length,
        pitch_width=pitch_width,
        failed_action_value=failed_action_value,
        xt=values.reshape(grid_x, grid_y),
        shots=shots,
        moves=moves,
        failed=failed,
        iterations=iterations,
        converged=converged,
    )


def action_value(
    grid: XTGrid,
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
    *,
    completed: bool = True,
) -> float:
    if not completed:
        return grid.failed_action_value
    bounds = {
        "grid_x": grid.grid_x,
        "grid_y": grid.grid_y,
        "pitch_length": grid.pitch_length,
        "pitch_width": grid.pitch_width,
    }
    start = cell_index(np.array([start_x]), np.array([start_y]), **bounds)
    end = cell_index(np.array([end_x]), np.array([end_y]), **bounds)
    return float(grid.xt[end[0][0], end[1][0]] - grid.xt[start[0][0], start[1][0]])


def values_added(grid: XTGrid, move_xy: np.ndarray) -> np.ndarray:
    if len(move_xy) == 0:
        return np.zeros(0, dtype=np.float64)
    bounds = {
        "grid_x": grid.grid_x,
        "grid_y": grid.grid_y,
        "pitch_length": grid.pitch_length,
        "pitch_width": grid.pitch_width,
    }
    start_x, start_y = cell_index(move_xy[:, 0], move_xy[:, 1], **bounds)
    end_x, end_y = cell_index(move_xy[:, 2], move_xy[:, 3], **bounds)
    return grid.xt[end_x, end_y] - grid.xt[start_x, start_y]


def cross_fit_value(
    grids: dict[str, XTGrid],
    fold: str,
    start_x: float,
    start_y: float,
    end_x: float,
    end_y: float,
) -> tuple[str, float]:
    """The fold named in the result is the one that was applied. It is the other half."""
    source = OTHER_FOLD[fold]
    return source, action_value(grids[source], start_x, start_y, end_x, end_y)


def season_folds(match_id: np.ndarray, match_date: np.ndarray) -> dict[int, str]:
    """Earlier half of the matches, by date then id, is 'first'."""
    order = sorted(
        (str(date), int(match)) for match, date in zip(match_id, match_date, strict=True)
    )
    if len(order) < 2:
        raise ValueError("cross-fitting needs at least two matches")
    half = len(order) // 2
    first = {match for _, match in order[:half]}
    return {match: "first" if match in first else "second" for _, match in order}


def fit_competition(competition_key: str, root: Path = ROOT) -> SurfaceReport:
    study = load_study()
    connection = duckdb.connect(str(database_path(root)))
    try:
        dates = connection.execute(
            """
            SELECT match_id, match_date
            FROM raw.matches
            WHERE competition_key = ?
            """,
            [competition_key],
        ).fetchdf()
        events = connection.execute(
            """
            SELECT
                match_id,
                id,
                type,
                x,
                y,
                CASE WHEN type = 'Pass' THEN pass_end_x ELSE carry_end_x END AS end_x,
                CASE WHEN type = 'Pass' THEN pass_end_y ELSE carry_end_y END AS end_y,
                pass_outcome,
                shot_xg
            FROM staging.events
            WHERE competition_key = ?
                AND (
                    (type = 'Pass' AND pass_outcome IS NULL AND pass_end_x IS NOT NULL)
                    OR (type = 'Pass' AND pass_outcome IS NOT NULL AND x IS NOT NULL)
                    OR (type = 'Carry' AND carry_end_x IS NOT NULL)
                    OR type = 'Shot'
                )
            """,
            [competition_key],
        ).fetchdf()
    finally:
        connection.close()

    folds = season_folds(dates["match_id"].to_numpy(), dates["match_date"].to_numpy())
    events["fold"] = events["match_id"].astype(int).map(folds)
    moves = events[
        events["type"].eq("Carry")
        | (events["type"].eq("Pass") & events["pass_outcome"].isna() & events["end_x"].notna())
    ]
    failed_passes = events[events["type"].eq("Pass") & events["pass_outcome"].notna()]
    shots = events[events["type"] == "Shot"]
    bounds = {
        "grid_x": study.xt_grid_x,
        "grid_y": study.xt_grid_y,
        "pitch_length": float(study.xt_pitch_length),
        "pitch_width": float(study.xt_pitch_width),
        "convergence": study.xt_convergence,
        "failed_action_value": study.xt_failed_action_value,
    }
    fitted = {
        fold: fit_xt(
            _move_rows(moves if fold == "full" else moves[moves["fold"] == fold]),
            _shot_rows(shots if fold == "full" else shots[shots["fold"] == fold]),
            fail_xy=_fail_rows(
                failed_passes if fold == "full" else failed_passes[failed_passes["fold"] == fold]
            ),
            **bounds,
        )
        for fold in ("full", "first", "second")
    }
    full = fitted["full"]
    move_xy = _move_rows(moves)
    added = np.empty(len(moves), dtype=np.float64)
    for fold, source in OTHER_FOLD.items():
        mask = (moves["fold"] == fold).to_numpy()
        added[mask] = values_added(fitted[source], move_xy[mask])
    added_full = values_added(full, move_xy)
    _store(
        root,
        competition_key,
        _grid_frame(competition_key, fitted),
        pd.DataFrame(
            {
                "competition_key": competition_key,
                "match_id": moves["match_id"].to_numpy(),
                "event_id": moves["id"].to_numpy(),
                "action_type": moves["type"].to_numpy(),
                "fold": moves["fold"].to_numpy(),
                "xt_added": added,
                "xt_added_full": added_full,
            }
        ),
    )
    report = _surface(full, fitted["first"], fitted["second"], study.xt_min_actions)
    _write_grid(root, competition_key, full, report.summary)
    return report


def _move_rows(frame: pd.DataFrame) -> np.ndarray:
    if frame.empty:
        return np.zeros((0, 4), dtype=np.float64)
    return frame[["x", "y", "end_x", "end_y"]].to_numpy(dtype=np.float64)


def _fail_rows(frame: pd.DataFrame) -> np.ndarray:
    if frame.empty:
        return np.zeros((0, 2), dtype=np.float64)
    return np.array(frame[["x", "y"]], dtype=np.float64, copy=True)


def _shot_rows(frame: pd.DataFrame) -> np.ndarray:
    if frame.empty:
        return np.zeros((0, 3), dtype=np.float64)
    values = np.array(frame[["x", "y", "shot_xg"]], dtype=np.float64, copy=True)
    values[:, 2] = np.nan_to_num(values[:, 2])
    return values


def _grid_frame(competition_key: str, grids: dict[str, XTGrid]) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for fold, grid in grids.items():
        for x in range(grid.grid_x):
            for y in range(grid.grid_y):
                rows.append(
                    {
                        "competition_key": competition_key,
                        "fold": fold,
                        "cell_x": x,
                        "cell_y": y,
                        "xt": float(grid.xt[x, y]),
                        "shots": float(grid.shots[x, y]),
                        "moves": float(grid.moves[x, y]),
                    }
                )
    return pd.DataFrame(rows)


def _store(
    root: Path,
    competition_key: str,
    grids: pd.DataFrame,
    actions: pd.DataFrame,
) -> None:
    connection = duckdb.connect(str(database_path(root)))
    try:
        connection.execute("CREATE SCHEMA IF NOT EXISTS xt")
        _replace(connection, "grids", competition_key, grids)
        _replace(connection, "actions", competition_key, actions)
    finally:
        connection.close()


def _replace(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    competition_key: str,
    frame: pd.DataFrame,
) -> None:
    connection.register("xt_incoming", frame)
    exists = connection.execute(
        """
        SELECT count(*)
        FROM information_schema.tables
        WHERE table_schema = 'xt' AND table_name = ?
        """,
        [table],
    ).fetchone()[0]
    if not exists:
        connection.execute(f"CREATE TABLE xt.{table} AS SELECT * FROM xt_incoming")
        connection.unregister("xt_incoming")
        return
    connection.execute(f"DELETE FROM xt.{table} WHERE competition_key = ?", [competition_key])
    columns = ", ".join(frame.columns)
    connection.execute(f"INSERT INTO xt.{table} ({columns}) SELECT {columns} FROM xt_incoming")
    connection.unregister("xt_incoming")


def _write_grid(root: Path, competition_key: str, grid: XTGrid, summary: dict) -> None:
    path = root / "web" / "public" / "data" / "xt" / f"{competition_key}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    cells = [
        {
            "x": x,
            "y": y,
            "xt": round(float(grid.xt[x, y]), 6),
            "actions": int(grid.shots[x, y] + grid.moves[x, y] + grid.failed[x, y]),
        }
        for x in range(grid.grid_x)
        for y in range(grid.grid_y)
    ]
    path.write_text(
        json.dumps(
            {
                "competition": competition_key,
                "grid_x": grid.grid_x,
                "grid_y": grid.grid_y,
                "pitch_length": grid.pitch_length,
                "pitch_width": grid.pitch_width,
                "converged": grid.converged,
                "iterations": grid.iterations,
                "surface": summary,
                "cells": cells,
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def _surface(full: XTGrid, first: XTGrid, second: XTGrid, min_actions: int) -> SurfaceReport:
    cell_width = full.pitch_length / full.grid_x
    centres_x = (np.arange(full.grid_x) + 0.5) * cell_width
    centres_y = (np.arange(full.grid_y) + 0.5) * (full.pitch_width / full.grid_y)
    actions = full.shots + full.moves + full.failed
    defensive = _weighted(full.xt, actions, centres_x < full.pitch_length / 3)
    middle = _weighted(
        full.xt,
        actions,
        (centres_x >= full.pitch_length / 3) & (centres_x < 2 * full.pitch_length / 3),
    )
    final = _weighted(full.xt, actions, centres_x >= 2 * full.pitch_length / 3)
    box_x = full.pitch_length - 18
    front = int(np.floor((box_x - 1e-9) / cell_width))
    if front * cell_width < box_x < (front + 1) * cell_width:
        front -= 1
    central = np.abs(centres_y - full.pitch_width / 2) <= 10
    wings = np.abs(centres_y - full.pitch_width / 2) > 22
    column = np.zeros(full.xt.shape, dtype=bool)
    column[front, :] = True
    centre = _weighted(full.xt, actions, column & central[np.newaxis, :])
    wing = _weighted(full.xt, actions, column & wings[np.newaxis, :])
    compared = np.zeros(full.xt.shape, dtype=bool)
    over = np.zeros(full.xt.shape, dtype=bool)
    largest = 0.0
    for half in (first, second):
        half_actions = half.shots + half.moves + half.failed
        enough = (actions >= min_actions) & (half_actions >= min_actions)
        gap = np.zeros(full.xt.shape, dtype=np.float64)
        usable = enough & (full.xt > 0)
        gap[usable] = np.abs(half.xt[usable] - full.xt[usable]) / full.xt[usable]
        gap[enough & (full.xt == 0) & (half.xt != 0)] = np.inf
        compared |= enough
        over |= enough & (gap > AGREEMENT)
        finite = gap[enough & np.isfinite(gap)]
        if len(finite):
            largest = max(largest, float(np.max(finite)))
    rises = final > middle > defensive
    centre_higher = centre > wing
    within = int(compared.sum()) > 0 and int(over.sum()) == 0
    front_start = front * cell_width
    text = "\n".join(
        [
            (
                f"xT: {'converged' if full.converged else 'DID NOT converge'} "
                f"in {full.iterations} iterations"
            ),
            (f"xT by third: defensive {defensive:.4f}, middle {middle:.4f}, final {final:.4f}"),
            (
                f"xT in front of the box, x {front_start:.1f}–{front_start + cell_width:.1f}: "
                f"centre {centre:.4f}, wings {wing:.4f}"
            ),
            (
                "xT halves: "
                f"{int(over.sum())} of {int(compared.sum())} cells "
                f"with at least {min_actions} actions differ from the full grid "
                f"by more than 10% (largest {largest:.1%})"
            ),
        ]
    )
    largest_gap = None if not np.isfinite(largest) else round(float(largest), 4)
    return SurfaceReport(
        converged=full.converged and first.converged and second.converged,
        rises=bool(rises),
        centre_higher=bool(centre_higher),
        within_ten_percent=within,
        text=text,
        summary={
            "defensive": round(float(defensive), 4),
            "middle": round(float(middle), 4),
            "final": round(float(final), 4),
            "centre": round(float(centre), 4),
            "wings": round(float(wing), 4),
            "cells_over_ten_percent": int(over.sum()),
            "cells_compared": int(compared.sum()),
            "largest_gap": largest_gap,
            "rises": bool(rises),
            "centre_higher": bool(centre_higher),
            "within_ten_percent": within,
        },
    )


def _weighted(values: np.ndarray, weights: np.ndarray, mask: np.ndarray) -> float:
    chosen = weights[mask]
    if chosen.sum() == 0:
        return 0.0
    return float(np.average(values[mask], weights=chosen))
