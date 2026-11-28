import duckdb

from chances_created.config import database_path
from tests.harness import build, event, lineup, period_markers, spell


def test_key_passes_carry_xa_dead_ball_and_low_quality(tmp_path) -> None:
    events = period_markers(1)
    events.extend(
        [
            event(
                id="corner-pass",
                index=10,
                player_id=10,
                player="Creator",
                pass_type="Corner",
                pass_shot_assist=True,
                pass_assisted_shot_id="low-shot",
                pass_recipient="Finisher",
                pass_recipient_id=11,
                timestamp="00:10:00.000",
                minute=10,
                second=0,
            ),
            event(
                id="low-shot",
                index=11,
                type="Shot",
                player_id=11,
                player="Finisher",
                shot_statsbomb_xg=0.03,
                shot_type="Open Play",
                shot_key_pass_id="corner-pass",
                timestamp="00:10:02.000",
                minute=10,
                second=2,
            ),
            event(
                id="open-pass",
                index=12,
                player_id=10,
                pass_shot_assist=True,
                pass_assisted_shot_id="open-shot",
                timestamp="00:20:00.000",
                minute=20,
                second=0,
            ),
            event(
                id="open-shot",
                index=13,
                type="Shot",
                player_id=12,
                shot_statsbomb_xg=0.2,
                shot_type="Open Play",
                shot_key_pass_id="open-pass",
                timestamp="00:20:01.000",
                minute=20,
                second=1,
            ),
            event(
                id="penalty-pass",
                index=14,
                player_id=10,
                pass_shot_assist=True,
                pass_assisted_shot_id="penalty",
                timestamp="00:30:00.000",
                minute=30,
                second=0,
            ),
            event(
                id="penalty",
                index=15,
                type="Shot",
                player_id=12,
                shot_statsbomb_xg=0.79,
                shot_type="Penalty",
                shot_key_pass_id="penalty-pass",
                timestamp="00:30:01.000",
                minute=30,
                second=1,
            ),
        ]
    )
    lineups = [lineup(10, [spell("Right Wing", "00:00", None, 1, None)], name="Creator")]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        rows = connection.execute(
            """
            SELECT pass_id, xa, dead_ball, low_quality, open_play, receiver_name
            FROM staging.key_passes
            ORDER BY pass_id
            """
        ).fetchall()
        penalties = connection.execute(
            "SELECT penalty_links FROM staging.key_pass_audit"
        ).fetchone()[0]
    finally:
        connection.close()
    assert penalties == 1
    assert rows == [
        ("corner-pass", 0.03, True, True, False, "Finisher"),
        ("open-pass", 0.2, False, False, True, None),
    ]
