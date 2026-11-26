import numpy as np
import pandas as pd
import pytest

from chances_created.analysis import (
    merge_small_groups,
    spearman_brown,
    spearman_with_interval,
    team_variance,
)


def test_spearman_brown_on_a_split_half_of_one_half() -> None:
    assert spearman_brown(0.5) == pytest.approx(0.667, abs=1e-3)


def test_the_bootstrap_interval_is_the_same_twice() -> None:
    values = np.arange(25, dtype=float)
    first = spearman_with_interval(values, values, draws=30, seed=7)
    second = spearman_with_interval(values, values, draws=30, seed=7)
    assert first == second
    assert first.rho == 1
    assert first.n == 25
    shaken = values + np.array([0.0, 1.0, -1.0, 0.5, -0.5] * 5)
    noisy = spearman_with_interval(values, shaken, draws=40, seed=3)
    again = spearman_with_interval(values, shaken, draws=40, seed=3)
    assert noisy == again
    assert noisy.ci_low <= noisy.rho <= noisy.ci_high


def test_a_group_with_19_players_is_merged() -> None:
    merged = merge_small_groups({"DM": 30, "CM": 19, "AM": 20}, minimum=20)
    assert merged == (("DM+CM", ("DM", "CM")), ("AM", ("AM",)))


def test_a_team_that_differs_explains_the_variance() -> None:
    rng = np.random.default_rng(0)
    frame = pd.DataFrame(
        {
            "team": ["A"] * 30 + ["B"] * 30,
            "y": np.concatenate([rng.normal(0, 0.1, 30), rng.normal(1, 0.1, 30)]),
        }
    )
    eta, icc = team_variance(frame, "y", "team")
    assert eta > 0.9
    assert icc > 0.9
