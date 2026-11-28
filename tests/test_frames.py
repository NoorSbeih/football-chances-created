import json

import duckdb
import pandas as pd
import pytest

from chances_created.config import database_path
from chances_created.extract import extract_competition
from chances_created.frames import write_frames
from chances_created.transform import transform
from tests.harness import COMPETITION, build, event, lineup, period_markers, spell


def _player(event_id: str, x: float, y: float, *, teammate: bool, actor: bool) -> dict:
    return {
        "competition_key": COMPETITION,
        "match_id": 1,
        "id": event_id,
        "location": json.dumps([x, y]),
        "teammate": teammate,
        "actor": actor,
        "keeper": False,
    }


def test_line_breaking_counts_opponents_between_the_pass(tmp_path) -> None:
    events = period_markers(1)
    events.extend(
        [
            event(
                id="break-pass",
                index=10,
                minute=10,
                second=0,
                timestamp="00:10:00.000",
                location="[70.0, 40.0]",
                pass_end_location="[95.0, 40.0]",
                pass_shot_assist=True,
                pass_assisted_shot_id="break-shot",
            ),
            event(
                id="break-shot",
                index=11,
                type="Shot",
                minute=10,
                second=1,
                timestamp="00:10:01.000",
                shot_statsbomb_xg=0.2,
                shot_type="Open Play",
                shot_key_pass_id="break-pass",
            ),
            event(
                id="short-pass",
                index=12,
                minute=12,
                second=0,
                timestamp="00:12:00.000",
                location="[70.0, 40.0]",
                pass_end_location="[75.0, 40.0]",
            ),
            event(
                id="one-defender",
                index=13,
                minute=14,
                second=0,
                timestamp="00:14:00.000",
                location="[70.0, 40.0]",
                pass_end_location="[90.0, 40.0]",
            ),
            event(
                id="incomplete",
                index=14,
                minute=16,
                second=0,
                timestamp="00:16:00.000",
                location="[70.0, 40.0]",
                pass_end_location="[95.0, 40.0]",
                pass_outcome="Incomplete",
            ),
            event(
                id="no-frame",
                index=15,
                minute=18,
                second=0,
                timestamp="00:18:00.000",
                location="[70.0, 40.0]",
                pass_end_location="[90.0, 40.0]",
            ),
            event(
                id="backward",
                index=16,
                minute=20,
                second=0,
                timestamp="00:20:00.000",
                location="[100.0, 40.0]",
                pass_end_location="[75.0, 40.0]",
            ),
            event(
                id="keeper-pass",
                index=17,
                player_id=99,
                player="Keeper",
                minute=22,
                second=0,
                timestamp="00:22:00.000",
                location="[70.0, 40.0]",
                pass_end_location="[95.0, 40.0]",
            ),
        ]
    )
    lineups = [
        lineup(10, [spell("Right Back", "00:00", None, 1, None)]),
        lineup(99, [spell("Goalkeeper", "00:00", None, 1, None)], name="Keeper"),
    ]
    build(tmp_path, events, lineups)
    freeze = [
        _player("break-pass", 70, 40, teammate=False, actor=True),
        _player("break-pass", 70, 40, teammate=False, actor=False),
        _player("break-pass", 80, 40, teammate=False, actor=False),
        _player("break-pass", 88, 40, teammate=False, actor=False),
        _player("break-pass", 60, 40, teammate=False, actor=False),
        _player("break-pass", 85, 40, teammate=True, actor=False),
        _player("short-pass", 71, 40, teammate=False, actor=False),
        _player("short-pass", 74, 40, teammate=False, actor=False),
        _player("one-defender", 80, 40, teammate=False, actor=False),
        _player("incomplete", 80, 40, teammate=False, actor=False),
        _player("incomplete", 88, 40, teammate=False, actor=False),
        _player("backward", 90, 40, teammate=False, actor=False),
        _player("keeper-pass", 80, 40, teammate=False, actor=False),
        _player("keeper-pass", 88, 40, teammate=False, actor=False),
    ]
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        connection.register("freeze_rows", pd.DataFrame(freeze))
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw")
        connection.execute("CREATE OR REPLACE TABLE raw.freeze_frames AS SELECT * FROM freeze_rows")
    finally:
        connection.close()
    transform(COMPETITION, root=tmp_path)

    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        rows = {
            row[0]: row[1:]
            for row in connection.execute(
                """
                SELECT pass_id, group_key, excluded, defenders_bypassed, line_breaking,
                       is_key_pass, final_third, receiver_space
                FROM staging.pass_frames
                ORDER BY pass_id
                """
            ).fetchall()
        }
        completed, framed = connection.execute(
            """
            SELECT completed_passes, framed_passes
            FROM staging.pass_frame_coverage
            WHERE competition_key = ?
            """,
            [COMPETITION],
        ).fetchone()
    finally:
        connection.close()

    assert "incomplete" not in rows
    assert "no-frame" not in rows
    assert rows["break-pass"] == ("FB", False, 2, True, True, True, 7.0)
    assert rows["short-pass"][:5] == ("FB", False, 2, False, False)
    assert rows["one-defender"][:6] == ("FB", False, 1, False, False, True)
    assert rows["backward"][:5] == ("FB", False, 1, False, False)
    assert rows["keeper-pass"][1] is True
    assert (completed, framed) == (6, 5)
    assert write_frames(tmp_path) is None


def test_frames_are_fetched_only_when_the_competition_has_them(tmp_path) -> None:
    calls: list[int] = []

    def frames(match_id: int) -> pd.DataFrame:
        calls.append(match_id)
        return pd.DataFrame(
            {
                "id": ["e"],
                "match_id": [match_id],
                "visible_area": [[0, 0, 120, 80]],
                "teammate": [False],
                "actor": [False],
                "keeper": [False],
                "location": [[80.0, 40.0]],
            }
        )

    extract_competition(
        competition_key="wc2022",
        competition_id=43,
        season_id=106,
        root=tmp_path,
        frames=True,
        matches_fetcher=lambda *_: pd.DataFrame({"match_id": [7]}),
        events_fetcher=lambda match_id: pd.DataFrame(
            {"match_id": [match_id], "id": ["e"], "type": ["Pass"]}
        ),
        lineups_fetcher=lambda match_id: pd.DataFrame(
            {"match_id": [match_id], "player_id": [1], "positions": ["[]"]}
        ),
        frames_fetcher=frames,
        workers=1,
    )
    assert calls == [7]
    again = extract_competition(
        competition_key="wc2022",
        competition_id=43,
        season_id=106,
        root=tmp_path,
        frames=True,
        matches_fetcher=lambda *_: pytest.fail("matches HTTP should not run"),
        events_fetcher=lambda *_: pytest.fail("events HTTP should not run"),
        lineups_fetcher=lambda *_: pytest.fail("lineups HTTP should not run"),
        frames_fetcher=lambda *_: pytest.fail("frames HTTP should not run"),
    )
    assert again.from_cache is True
    assert again.frame_http_fetches == 0
