from pathlib import Path

import duckdb
import pandas as pd

from chances_created.extract import extract_competition
from chances_created.inspect import connect, key_pass_link
from chances_created.load import load_raw


def _events(match_id: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": [match_id, match_id],
            "id": [f"pass-{match_id}", f"shot-{match_id}"],
            "type": ["Pass", "Shot"],
            "pass_shot_assist": [True, None],
            "pass_goal_assist": [None, None],
            "pass_assisted_shot_id": [f"shot-{match_id}", None],
            "shot_key_pass_id": [None, f"pass-{match_id}"],
            "shot_type": [None, "Open Play"],
            "location": [[20.0, 40.0], [110.0, 40.0]],
        }
    )


def _lineups(match_id: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": [match_id],
            "player_id": [7],
            "player_name": ["A Player"],
            "team_id": [1],
            "team_name": ["Arsenal"],
            "positions": [
                [
                    {
                        "position": "Right Back",
                        "from": "00:00",
                        "to": None,
                        "from_period": 1,
                        "to_period": None,
                    }
                ]
            ],
        }
    )


def _load(tmp_path: Path, key: str, match_ids: list[int]) -> None:
    extract_competition(
        competition_key=key,
        competition_id=2,
        season_id=27,
        root=tmp_path,
        matches_fetcher=lambda *_: pd.DataFrame(
            {"match_id": match_ids, "home_team": ["Arsenal"] * len(match_ids)}
        ),
        events_fetcher=_events,
        lineups_fetcher=_lineups,
    )
    load_raw(key, tmp_path)


def test_load_keeps_both_competitions(tmp_path: Path) -> None:
    _load(tmp_path, "pl2015", [11])
    _load(tmp_path, "wsl2020", [21])
    loaded = load_raw("pl2015", tmp_path)
    connection = duckdb.connect(str(loaded.database))
    try:
        counts = connection.execute(
            """
            SELECT competition_key, count(*)
            FROM raw.events
            GROUP BY 1
            ORDER BY 1
            """
        ).fetchall()
        location = connection.execute(
            "SELECT location FROM raw.events WHERE id = 'pass-11'"
        ).fetchone()[0]
    finally:
        connection.close()
    assert counts == [("pl2015", 2), ("wsl2020", 2)]
    assert loaded.match_count == 1
    assert loaded.lineup_count == 1
    assert location == "[20.0, 40.0]"


def test_key_pass_link_is_one_to_one(tmp_path: Path) -> None:
    _load(tmp_path, "pl2015", [11, 12])
    connection = connect(tmp_path)
    try:
        link = key_pass_link(connection, "pl2015")
    finally:
        connection.close()
    assert link.key_passes == 2
    assert link.shots_with_key_pass == 2
    assert link.one_to_one is True


def test_a_shot_without_its_pass_fails_the_link(tmp_path: Path) -> None:
    def events(match_id: int) -> pd.DataFrame:
        frame = _events(match_id)
        frame.loc[frame["type"] == "Pass", "pass_shot_assist"] = None
        return frame

    extract_competition(
        competition_key="pl2015",
        competition_id=2,
        season_id=27,
        root=tmp_path,
        matches_fetcher=lambda *_: pd.DataFrame({"match_id": [11], "home_team": ["Arsenal"]}),
        events_fetcher=events,
        lineups_fetcher=_lineups,
    )
    load_raw("pl2015", tmp_path)
    connection = connect(tmp_path)
    try:
        link = key_pass_link(connection, "pl2015")
    finally:
        connection.close()
    assert link.shots_missing_key_pass == 1
    assert link.one_to_one is False
