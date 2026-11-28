import pytest

from chances_created.config import (
    ConfigError,
    competition_keys,
    get_competition,
    load_position_groups,
    load_study,
    position_group_for,
)


def test_competitions_match_the_open_data_ids() -> None:
    assert competition_keys() == ("pl2015", "wsl2020", "wc2022", "euro2020", "euro2024")
    pl = get_competition("pl2015")
    assert (pl.competition_id, pl.season_id, pl.role, pl.frames) == (2, 27, "main", False)
    wsl = get_competition("wsl2020")
    assert (wsl.competition_id, wsl.season_id, wsl.frames) == (37, 90, False)
    assert get_competition("wc2022").frames is True
    assert get_competition("euro2020").season_id == 43
    assert get_competition("euro2024").season_id == 282


def test_unknown_competition_names_the_known_keys() -> None:
    with pytest.raises(ConfigError, match="euro2024"):
        get_competition("laliga")


def test_position_map_follows_the_plan_and_excludes_goalkeepers() -> None:
    groups = {group.key: group for group in load_position_groups()}
    assert groups["FB"].positions == (
        "Left Back",
        "Right Back",
        "Left Wing Back",
        "Right Wing Back",
    )
    assert "Left Midfield" in groups["W"].positions
    assert "Right Midfield" in groups["W"].positions
    assert "Left Center Midfield" in groups["CM"].positions
    assert groups["GK"].excluded is True
    assert position_group_for("Right Wing").key == "W"
    assert position_group_for("Goalkeeper").excluded is True


def test_study_thresholds_are_the_locked_ones() -> None:
    study = load_study()
    assert study.minutes_floor == 900
    assert study.primary_share == 0.60
    assert study.named_player_floor == 1500
    assert study.min_players_for_correlation == 20
    assert study.low_quality_xg == 0.05
    assert study.dead_ball_types == ("Corner", "Free Kick", "Throw-in")
    assert study.progressive_remaining_share == 0.25
    assert study.sca_actions_before_shot == 2
    assert study.sca_count_carries is False
    assert (study.xt_grid_x, study.xt_grid_y) == (16, 12)
    assert study.xt_convergence == 1e-6
    assert study.xt_failed_action_value == 0
    assert study.xt_min_actions == 100
    assert study.bootstrap_draws == 2000
    assert study.receiver_min_receptions == 20
    assert study.line_break_defenders == 2
    assert study.final_third_x == 80
