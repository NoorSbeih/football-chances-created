import duckdb
import pandas as pd
import pytest

from chances_created.config import database_path
from chances_created.inspect import ordered_intervals, parse_clock, period_bounds, spell_seconds
from tests.harness import build, event, lineup, period_markers, spell

PERIODS = {1: (0.0, 48 * 60 + 38.0), 2: (45 * 60.0, 50 * 60 + 38.0)}


def test_a_full_match_includes_stoppage_in_both_halves() -> None:
    seconds = spell_seconds(
        {"from": "00:00", "to": None, "from_period": 1, "to_period": None},
        PERIODS,
    )
    assert seconds == pytest.approx((48 * 60 + 38) + (50 * 60 + 38))


def test_a_second_half_substitute_starts_at_the_given_clock() -> None:
    seconds = spell_seconds(
        {"from": "60:00", "to": None, "from_period": 2, "to_period": None},
        PERIODS,
    )
    assert seconds == pytest.approx((50 * 60 + 38) - 15 * 60)


def test_a_spell_that_crosses_half_time_keeps_the_first_half_stoppage() -> None:
    seconds = spell_seconds(
        {"from": "00:00", "to": "91:05", "from_period": 1, "to_period": 2},
        PERIODS,
    )
    second_half = (91 * 60 + 5) - 45 * 60
    assert seconds == pytest.approx((48 * 60 + 38) + second_half)


def test_a_first_half_exit_does_not_use_the_second_half_clock() -> None:
    seconds = spell_seconds(
        {"from": "00:00", "to": "21:41", "from_period": 1, "to_period": 1},
        PERIODS,
    )
    assert seconds == pytest.approx(21 * 60 + 41)


def test_a_half_time_shift_stored_backwards_is_reordered() -> None:
    # Chelsea 2-0 Arsenal, 2015-09-19. Özil's Right Wing spell is stored as
    # period 2 45:12 then period 1 47:40. The events put 47:40 in the first
    # half and 45:12 twelve seconds into the second.
    periods = {1: (0.0, 48 * 60 + 38.326), 2: (45 * 60.0, 50 * 60 + 38.204)}
    spells = [
        {
            "position": "Center Attacking Midfield",
            "from": "00:00",
            "to": "45:12",
            "from_period": 1,
            "to_period": 2,
        },
        {
            "position": "Right Wing",
            "from": "45:12",
            "to": "47:40",
            "from_period": 2,
            "to_period": 1,
        },
        {
            "position": "Center Attacking Midfield",
            "from": "47:40",
            "to": "74:33",
            "from_period": 1,
            "to_period": 2,
        },
    ]
    intervals, repaired = ordered_intervals(spells, periods)
    assert repaired is True
    assert [position for position, _start, _end in intervals] == [
        "Center Attacking Midfield",
        "Right Wing",
        "Center Attacking Midfield",
    ]
    _position, wing_start, wing_end = intervals[1]
    first_half_left = (48 * 60 + 38.326) - (47 * 60 + 40)
    assert wing_end - wing_start == pytest.approx(first_half_left + 12)


def test_sql_minutes_follow_the_spell_clocks(tmp_path) -> None:
    events = period_markers(1)
    events += period_markers(2, first_length=(48, 38), second_length=None)
    lineups = [
        lineup(
            1,
            [
                spell("Right Back", "00:00", "60:00", 1, 2),
                spell("Right Wing", "60:00", None, 2, None),
            ],
            name="Fullback",
        ),
        lineup(2, [spell("Center Forward", "60:00", None, 2, None)], name="Substitute", match_id=1),
        lineup(
            3,
            [spell("Right Back", "00:00", None, 1, None)],
            name="Stoppage",
            match_id=2,
        ),
    ]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        rows = connection.execute(
            """
            SELECT player_name, group_key, minutes
            FROM staging.player_minutes
            ORDER BY player_name, group_key
            """
        ).fetchall()
    finally:
        connection.close()
    assert rows == [
        ("Fullback", "FB", pytest.approx(60)),
        ("Fullback", "W", pytest.approx(30)),
        ("Stoppage", "FB", pytest.approx(48 + 38 / 60)),
        ("Substitute", "ST", pytest.approx(30)),
    ]


def test_eleven_players_match_the_match_length_and_a_red_card_is_excepted(tmp_path) -> None:
    events = period_markers(1)
    events.append(
        event(
            id="red",
            type="Foul Committed",
            player_id=11,
            player="Dismissed",
            foul_committed_card="Red Card",
            timestamp="00:15:00.000",
            minute=60,
            second=0,
            period=2,
        )
    )
    lineups = [
        lineup(player_id, [spell("Right Back", "00:00", None, 1, None)], name=f"Player {player_id}")
        for player_id in range(1, 11)
    ]
    lineups.append(lineup(11, [spell("Right Back", "00:00", "60:00", 1, 2)], name="Dismissed"))
    summary = build(tmp_path, events, lineups)
    assert summary.unexplained_gaps == ()
    assert len(summary.excepted_gaps) == 1
    assert summary.excepted_gaps[0].gap_minutes == pytest.approx(30)


def test_a_full_side_is_eleven_times_the_match_length(tmp_path) -> None:
    lineups = [
        lineup(
            player_id,
            [spell("Goalkeeper" if player_id == 1 else "Right Back", "00:00", None, 1, None)],
        )
        for player_id in range(1, 12)
    ]
    summary = build(tmp_path, period_markers(1), lineups)
    assert summary.unexplained_gaps == ()
    assert summary.excepted_gaps == ()
    assert summary.team_matches == 1


def test_primary_group_uses_the_share_and_the_minutes_floor(tmp_path) -> None:
    events = period_markers(1, first_length=(100, 0), second_length=None)
    events += period_markers(2, first_length=(899, 0), second_length=None)
    events += period_markers(3, first_length=(900, 0), second_length=None)
    lineups = [
        lineup(
            1,
            [
                spell("Right Back", "00:00", "60:00", 1, 1),
                spell("Right Wing", "60:00", None, 1, None),
            ],
            name="Sixty",
        ),
        lineup(
            2,
            [
                spell("Right Back", "00:00", "59:00", 1, 1),
                spell("Right Wing", "59:00", None, 1, None),
            ],
            name="Fifty nine",
        ),
        lineup(
            3,
            [spell("Right Back", "00:00", None, 1, None)],
            name="Short",
            match_id=2,
        ),
        lineup(
            4,
            [spell("Right Back", "00:00", None, 1, None)],
            name="Qualified",
            match_id=3,
        ),
    ]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        rows = connection.execute(
            """
            SELECT player_name, primary_group, in_study
            FROM staging.player_primary
            ORDER BY player_name
            """
        ).fetchall()
    finally:
        connection.close()
    assert rows == [
        ("Fifty nine", "mixed", False),
        ("Qualified", "FB", True),
        ("Short", "FB", False),
        ("Sixty", "FB", False),
    ]


def test_a_half_time_shift_stored_backwards_is_reordered_in_sql(tmp_path) -> None:
    events = period_markers(1, first_length=(48, 38), second_length=(50, 38))
    lineups = [
        lineup(
            1,
            [
                spell("Center Attacking Midfield", "00:00", "45:12", 1, 2),
                spell("Right Wing", "45:12", "47:40", 2, 1),
                spell("Center Attacking Midfield", "47:40", "74:33", 1, 2),
            ],
            name="Ozil",
        )
    ]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        wing = connection.execute(
            """
            SELECT minutes
            FROM staging.player_spells
            WHERE position_name = 'Right Wing'
            """
        ).fetchone()[0]
    finally:
        connection.close()
    first_half_left = (48 * 60 + 38) - (47 * 60 + 40)
    assert wing == pytest.approx((first_half_left + 12) / 60)


def test_a_substitution_does_not_keep_the_player_on_for_a_later_shift(tmp_path) -> None:
    events = period_markers(1)
    events.append(
        event(
            id="sub",
            type="Substitution",
            player_id=11,
            player="Departed",
            timestamp="00:00:00.000",
            minute=45,
            second=0,
            period=2,
        )
    )
    lineups = [
        lineup(player_id, [spell("Right Back", "00:00", None, 1, None)])
        for player_id in range(1, 11)
    ]
    lineups.append(
        lineup(
            11,
            [
                spell("Left Wing", "00:00", "45:00", 1, 2),
                spell("Left Wing", "45:00", None, 2, None),
            ],
            name="Departed",
        )
    )
    lineups.append(lineup(12, [spell("Left Wing", "45:00", None, 2, None)], name="Replacement"))
    summary = build(tmp_path, events, lineups)
    assert summary.unexplained_gaps == ()
    assert summary.excepted_gaps == ()


def test_treatment_before_a_return_still_counts_as_time_on_the_pitch(tmp_path) -> None:
    lineups = [
        lineup(player_id, [spell("Right Back", "00:00", None, 1, None)])
        for player_id in range(1, 11)
    ]
    lineups.append(
        lineup(
            11,
            [
                spell("Center Forward", "00:00", "60:00", 1, 2),
                spell("Center Forward", "63:00", None, 2, None),
            ],
            name="Treated",
        )
    )
    summary = build(tmp_path, period_markers(1), lineups)
    assert summary.unexplained_gaps == ()
    assert summary.excepted_gaps == ()


def test_a_player_who_retires_is_an_exception_not_a_failed_check(tmp_path) -> None:
    events = period_markers(1)
    lineups = [
        lineup(player_id, [spell("Right Back", "00:00", None, 1, None)])
        for player_id in range(1, 11)
    ]
    lineups.append(
        lineup(
            11,
            [spell("Center Forward", "00:00", "70:00", 1, 2, end_reason="Player Off (Permanent)")],
            name="Retired",
        )
    )
    summary = build(tmp_path, events, lineups)
    assert summary.unexplained_gaps == ()
    assert len(summary.excepted_gaps) == 1
    assert summary.excepted_gaps[0].gap_minutes == pytest.approx(20)


def test_period_origin_comes_from_half_start() -> None:
    events = pd.DataFrame(
        {
            "match_id": [7, 7, 7],
            "period": [1, 1, 2],
            "timestamp": ["00:00:00.000", "00:48:38.000", "00:00:00.000"],
            "minute": [0, 48, 45],
            "second": [0, 38, 0],
            "type": ["Half Start", "Half End", "Half Start"],
        }
    )
    bounds = period_bounds(events)
    assert bounds[7][1] == (0.0, parse_clock("00:48:38.000"))
    assert bounds[7][2][0] == 45 * 60
