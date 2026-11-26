import duckdb

from chances_created.config import database_path, load_study
from tests.harness import build, event, lineup, period_markers, spell


def _pitch() -> tuple[list[dict], list[dict]]:
    return period_markers(1), [
        lineup(99, [spell("Right Back", "00:00", None, 1, None)], name="Unused")
    ]


def test_the_last_two_counted_actions_are_shot_creating(tmp_path) -> None:
    markers, lineups = _pitch()
    events = markers + [
        event(
            id="pass",
            index=10,
            type="Pass",
            player_id=1,
            player="Passer",
            possession=1,
        ),
        event(
            id="carry",
            index=11,
            type="Carry",
            player_id=2,
            player="Carrier",
            possession=1,
            location="[80.0, 40.0]",
            carry_end_location="[90.0, 40.0]",
        ),
        event(
            id="dribble",
            index=12,
            type="Dribble",
            dribble_outcome="Complete",
            player_id=2,
            player="Carrier",
            possession=1,
        ),
        event(
            id="shot",
            index=13,
            type="Shot",
            player_id=3,
            player="Shooter",
            shot_statsbomb_xg=0.2,
            possession=1,
        ),
        event(
            id="old-pass",
            index=1,
            type="Pass",
            player_id=4,
            player="Earlier",
            possession=7,
        ),
        event(
            id="lone-shot",
            index=20,
            type="Shot",
            player_id=3,
            player="Shooter",
            shot_statsbomb_xg=0.1,
            possession=8,
        ),
    ]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        created = connection.execute(
            """
            SELECT shot_id, player_name, action_type, action_order
            FROM staging.sca
            ORDER BY shot_id, action_order
            """
        ).fetchall()
    finally:
        connection.close()
    assert created == [
        ("shot", "Carrier", "Dribble", 1),
        ("shot", "Passer", "Pass", 2),
    ]


def test_a_foul_and_the_free_kick_each_create_the_shot(tmp_path) -> None:
    markers, lineups = _pitch()
    events = markers + [
        event(
            id="foul",
            index=10,
            type="Foul Won",
            player_id=1,
            player="Fouled",
            possession=1,
        ),
        event(
            id="kick",
            index=11,
            type="Pass",
            pass_type="Free Kick",
            pass_shot_assist=True,
            pass_assisted_shot_id="shot",
            player_id=2,
            player="Taker",
            possession=1,
        ),
        event(
            id="shot",
            index=12,
            type="Shot",
            player_id=3,
            player="Shooter",
            shot_statsbomb_xg=0.05,
            shot_key_pass_id="kick",
            possession=1,
        ),
    ]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        created = connection.execute(
            """
            SELECT player_name, action_type
            FROM staging.sca
            ORDER BY action_order
            """
        ).fetchall()
        pre_assist = connection.execute("SELECT player_name FROM staging.pre_assists").fetchone()
    finally:
        connection.close()
    assert created == [("Taker", "Pass"), ("Fouled", "Foul Won")]
    assert pre_assist == ("Fouled",)


def test_one_player_can_take_both_shot_creating_actions(tmp_path) -> None:
    markers, lineups = _pitch()
    events = markers + [
        event(
            id="pass",
            index=10,
            type="Pass",
            pass_shot_assist=True,
            pass_assisted_shot_id="shot",
            player_id=1,
            player="Both",
            possession=1,
        ),
        event(
            id="dribble",
            index=11,
            type="Dribble",
            dribble_outcome="Complete",
            player_id=1,
            player="Both",
            possession=1,
        ),
        event(
            id="shot",
            index=12,
            type="Shot",
            player_id=1,
            player="Both",
            shot_statsbomb_xg=0.4,
            possession=1,
        ),
    ]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        rows = connection.execute(
            "SELECT player_name FROM staging.sca ORDER BY action_order"
        ).fetchall()
        pre_assists = connection.execute("SELECT count(*) FROM staging.pre_assists").fetchone()[0]
    finally:
        connection.close()
    assert rows == [("Both",), ("Both",)]
    assert pre_assists == 0


def test_progressive_passes_and_box_entries_follow_the_pitch(tmp_path) -> None:
    study = load_study()
    length = study.xt_pitch_length
    goal_y = study.xt_pitch_width / 2
    start_x = length / 2
    start_dist = length - start_x
    closed_x = length - start_dist * (1 - study.progressive_remaining_share) + 5
    short_x = length - start_dist * (1 - study.progressive_remaining_share) - 5
    markers, lineups = _pitch()
    events = markers + [
        event(
            id="closed",
            index=10,
            player_id=1,
            player="Progressive",
            location=f"[{start_x}, {goal_y}]",
            pass_end_location=f"[{closed_x}, {goal_y}]",
        ),
        event(
            id="short",
            index=11,
            player_id=1,
            location=f"[{start_x}, {goal_y}]",
            pass_end_location=f"[{short_x}, {goal_y}]",
        ),
        event(
            id="from-the-back",
            index=12,
            player_id=1,
            location=f"[{length / 3 - 5}, {goal_y}]",
            pass_end_location=f"[{length - 8}, {goal_y}]",
        ),
        event(
            id="into-box",
            index=13,
            player_id=2,
            player="Boxer",
            location=f"[{length - 19}, {goal_y}]",
            pass_end_location=f"[{length - 16}, {goal_y}]",
        ),
        event(
            id="incomplete",
            index=14,
            player_id=2,
            pass_outcome="Incomplete",
            location=f"[{start_x}, {goal_y}]",
            pass_end_location=f"[{length - 5}, {goal_y}]",
        ),
        event(
            id="carry-in",
            index=15,
            type="Carry",
            player_id=3,
            player="Carrier",
            location=f"[{length - 25}, {goal_y}]",
            carry_end_location=f"[{length - 10}, {goal_y}]",
        ),
    ]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        progressive = connection.execute(
            "SELECT pass_id FROM staging.progressive_passes ORDER BY pass_id"
        ).fetchall()
        entries = connection.execute(
            "SELECT action_id, action_type FROM staging.box_entries ORDER BY action_id"
        ).fetchall()
    finally:
        connection.close()
    assert progressive == [("closed",), ("into-box",)]
    assert ("from-the-back",) not in progressive
    assert entries == [("carry-in", "Carry"), ("from-the-back", "Pass"), ("into-box", "Pass")]
