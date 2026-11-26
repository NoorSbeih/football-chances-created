"""Build a tiny warehouse from hand-written events and lineups. No network."""

from __future__ import annotations

import json
from pathlib import Path

import duckdb
import pandas as pd

from chances_created.config import database_path
from chances_created.transform import transform

COMPETITION = "toy"


def build(tmp_path: Path, events: list[dict], lineups: list[dict]):
    database = database_path(tmp_path)
    database.parent.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(events)
    players = pd.DataFrame(lineups)
    connection = duckdb.connect(str(database))
    try:
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw")
        connection.register("events_frame", frame)
        connection.register("lineups_frame", players)
        connection.execute("CREATE OR REPLACE TABLE raw.events AS SELECT * FROM events_frame")
        connection.execute("CREATE OR REPLACE TABLE raw.lineups AS SELECT * FROM lineups_frame")
    finally:
        connection.close()
    return transform(COMPETITION, root=tmp_path)


def event(**overrides: object) -> dict:
    row: dict[str, object] = {
        "competition_key": COMPETITION,
        "match_id": 1,
        "id": "e",
        "index": 1,
        "period": 1,
        "timestamp": "00:00:00.000",
        "minute": 0,
        "second": 0,
        "type": "Pass",
        "team": "Arsenal",
        "team_id": 1,
        "player": "A Player",
        "player_id": 10,
        "possession": 1,
        "possession_team": "Arsenal",
        "possession_team_id": 1,
        "play_pattern": "Regular Play",
        "location": "[60.0, 40.0]",
        "pass_end_location": None,
        "carry_end_location": None,
        "pass_type": None,
        "pass_outcome": None,
        "pass_height": None,
        "pass_cross": False,
        "pass_cut_back": False,
        "pass_through_ball": False,
        "pass_switch": False,
        "pass_shot_assist": False,
        "pass_goal_assist": False,
        "pass_assisted_shot_id": None,
        "pass_recipient": None,
        "pass_recipient_id": None,
        "shot_statsbomb_xg": None,
        "shot_type": None,
        "shot_outcome": None,
        "shot_key_pass_id": None,
        "dribble_outcome": None,
        "foul_committed_card": None,
        "bad_behaviour_card": None,
    }
    row.update(overrides)
    return row


def period_markers(
    match_id: int,
    *,
    first_length: tuple[int, int] = (45, 0),
    second_length: tuple[int, int] | None = (45, 0),
    team: str = "Arsenal",
    team_id: int = 1,
) -> list[dict]:
    """Half start and half end rows. Lengths are (minute, second) on the period clock."""
    rows = [
        event(
            id=f"hs-{match_id}-1",
            match_id=match_id,
            period=1,
            timestamp="00:00:00.000",
            minute=0,
            second=0,
            type="Half Start",
            team=team,
            team_id=team_id,
        ),
        event(
            id=f"he-{match_id}-1",
            match_id=match_id,
            period=1,
            timestamp=_period_timestamp(*first_length),
            minute=first_length[0],
            second=first_length[1],
            type="Half End",
            team=team,
            team_id=team_id,
        ),
    ]
    if second_length is not None:
        rows.extend(
            [
                event(
                    id=f"hs-{match_id}-2",
                    match_id=match_id,
                    period=2,
                    timestamp="00:00:00.000",
                    minute=45,
                    second=0,
                    type="Half Start",
                    team=team,
                    team_id=team_id,
                ),
                event(
                    id=f"he-{match_id}-2",
                    match_id=match_id,
                    period=2,
                    timestamp=_period_timestamp(*second_length),
                    minute=45 + second_length[0],
                    second=second_length[1],
                    type="Half End",
                    team=team,
                    team_id=team_id,
                ),
            ]
        )
    return rows


def lineup(
    player_id: int,
    spells: list[dict],
    *,
    match_id: int = 1,
    name: str = "A Player",
    team: str = "Arsenal",
    team_id: int = 1,
) -> dict:
    return {
        "competition_key": COMPETITION,
        "match_id": match_id,
        "team_id": team_id,
        "team_name": team,
        "player_id": player_id,
        "player_name": name,
        "positions": json.dumps(spells),
    }


def spell(
    position: str,
    from_clock: str,
    to_clock: str | None,
    from_period: int,
    to_period: int | None,
    end_reason: str | None = None,
) -> dict:
    return {
        "position": position,
        "from": from_clock,
        "to": to_clock,
        "from_period": from_period,
        "to_period": to_period,
        "end_reason": end_reason,
    }


def _period_timestamp(minute: int, second: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}:{second:02d}.000"
