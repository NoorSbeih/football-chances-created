import numpy as np
import pytest

from chances_created.xt import action_value, cross_fit_value, fit_xt, season_folds

PITCH = {
    "grid_x": 2,
    "grid_y": 2,
    "pitch_length": 2.0,
    "pitch_width": 2.0,
    "convergence": 1e-6,
}


def test_a_two_by_two_grid_matches_the_hand_calculation() -> None:
    # (0, 0): one shot of 0.1 and one move into (1, 0).
    # xT = 0.5 * 0.1 + 0.5 * xT(1, 0) = 0.25 once (1, 0) has settled.
    # (1, 0): one shot of 0.4 and nowhere to move, so xT = 0.4.
    moves = np.array([[0.2, 0.2, 1.2, 0.2]])
    shots = np.array([[0.2, 0.2, 0.1], [1.2, 0.2, 0.4]])
    grid = fit_xt(moves, shots, **PITCH)
    assert grid.converged
    assert grid.xt[1, 0] == pytest.approx(0.4)
    assert grid.xt[0, 0] == pytest.approx(0.25)
    assert grid.xt[0, 1] == pytest.approx(0.0)
    added = action_value(grid, 0.2, 0.2, 1.2, 0.2)
    assert added == pytest.approx(0.15)
    assert added > 0
    assert action_value(grid, 0.2, 0.2, 1.2, 0.2, completed=False) == 0


def test_a_failed_pass_is_worth_nothing() -> None:
    grid = fit_xt(
        np.zeros((0, 4)),
        np.array([[1.2, 0.2, 0.4]]),
        fail_xy=np.array([[1.2, 0.2]]),
        **PITCH,
    )
    assert grid.xt[1, 0] == pytest.approx(0.2)
    assert action_value(grid, 1.2, 0.2, 1.8, 0.2, completed=False) == 0


def test_cross_fitting_applies_the_other_half() -> None:
    first = fit_xt(np.zeros((0, 4)), np.array([[1.5, 0.5, 0.8]]), **PITCH)
    second = fit_xt(np.zeros((0, 4)), np.array([[1.5, 0.5, 0.2]]), **PITCH)
    source, value = cross_fit_value({"first": first, "second": second}, "first", 0.2, 0.2, 1.5, 0.5)
    assert source == "second"
    assert value == pytest.approx(0.2)
    assert action_value(first, 0.2, 0.2, 1.5, 0.5) == pytest.approx(0.8)


def test_the_earlier_matches_are_the_first_half() -> None:
    folds = season_folds(
        np.array([4, 1, 2, 3]),
        np.array(["2015-08-08", "2015-08-01", "2016-05-01", "2015-12-01"]),
    )
    assert folds == {1: "first", 4: "first", 3: "second", 2: "second"}
