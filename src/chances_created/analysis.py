"""Correlations, reliability, prediction, team effects, and receiver dependence.

Rates are per 90. Overall uses every outfield minute. A position uses the
minutes and the events in the player's primary group. A group with fewer than
the configured number of players is merged with the adjacent group that has
more players. The merge is stated. Named lists keep players with at least the
named-player minutes.

The bootstrap resamples players. The seed is fixed, so the same run prints
the same intervals.
"""

from __future__ import annotations

import warnings
from dataclasses import dataclass
from pathlib import Path

import duckdb
import numpy as np
import pandas as pd
import statsmodels.formula.api as smf
from scipy.stats import rankdata, spearmanr

from chances_created.config import ROOT, database_path, load_study
from chances_created.transform import _statements

SEED = 0
GROUP_ORDER = ("CB", "FB", "DM", "CM", "AM", "W", "ST")
MART_FILES = (
    "marts/10_player_season.sql",
    "marts/11_player_halves.sql",
    "marts/12_position_summary.sql",
)
AGREEMENT = (
    "xa",
    "sca",
    "xt_added",
    "xg_chain",
    "xg_buildup",
    "progressive_passes",
    "box_entries",
)
RELIABILITY = (
    "chances_created",
    "xa",
    "sca",
    "xt_added",
    "xg_chain",
    "xg_buildup",
    "progressive_passes",
    "box_entries",
)
PREDICTORS = ("chances_created", "xa", "sca", "xt_added")
PREDICTION_TARGETS = ("xa", "assists")
TEAM_METRICS = (
    "chances_created",
    "xa",
    "sca",
    "xt_added",
    "xg_chain",
    "xg_buildup",
    "progressive_passes",
    "box_entries",
    "adjusted_chances",
)


@dataclass(frozen=True)
class Metric:
    key: str
    total: str
    primary_total: str
    per_90: str
    primary_per_90: str


METRICS = (
    Metric(
        "chances_created", "chances", "primary_chances", "chances_per_90", "primary_chances_per_90"
    ),
    Metric("xa", "xa", "primary_xa", "xa_per_90", "primary_xa_per_90"),
    Metric("assists", "assists", "primary_assists", "assists_per_90", "primary_assists_per_90"),
    Metric("sca", "sca", "primary_sca", "sca_per_90", "primary_sca_per_90"),
    Metric("xt_added", "xt_added", "primary_xt_added", "xt_per_90", "primary_xt_per_90"),
    Metric(
        "xg_chain", "xg_chain", "primary_xg_chain", "xg_chain_per_90", "primary_xg_chain_per_90"
    ),
    Metric(
        "xg_buildup",
        "xg_buildup",
        "primary_xg_buildup",
        "xg_buildup_per_90",
        "primary_xg_buildup_per_90",
    ),
    Metric(
        "progressive_passes",
        "progressive_passes",
        "primary_progressive_passes",
        "progressive_per_90",
        "primary_progressive_per_90",
    ),
    Metric(
        "box_entries",
        "box_entries",
        "primary_box_entries",
        "box_entries_per_90",
        "primary_box_entries_per_90",
    ),
)
BY_KEY = {metric.key: metric for metric in METRICS}


@dataclass(frozen=True)
class Interval:
    rho: float
    ci_low: float
    ci_high: float
    n: int


@dataclass(frozen=True)
class AnalysisReport:
    text: str


def spearman_brown(split_half_r: float) -> float:
    """Full-length reliability from a correlation between two halves."""
    if not np.isfinite(split_half_r) or split_half_r <= -1:
        return float("nan")
    return (2 * split_half_r) / (1 + split_half_r)


def spearman_with_interval(
    x: np.ndarray,
    y: np.ndarray,
    *,
    draws: int,
    seed: int,
) -> Interval:
    """Spearman rho and a percentile bootstrap interval. Same seed, same interval."""
    left = np.asarray(x, dtype=float)
    right = np.asarray(y, dtype=float)
    n = int(len(left))
    if n < 3 or n != len(right):
        return Interval(float("nan"), float("nan"), float("nan"), n)
    point = spearmanr(left, right).statistic
    rng = np.random.default_rng(seed)
    index = rng.integers(0, n, size=(draws, n))
    samples = _row_spearman(left[index], right[index])
    finite = samples[np.isfinite(samples)]
    if len(finite) < draws / 2:
        low = high = float("nan")
    else:
        low, high = (float(value) for value in np.quantile(finite, [0.025, 0.975]))
    return Interval(float(point), low, high, n)


def merge_small_groups(
    counts: dict[str, int],
    minimum: int,
) -> tuple[tuple[str, tuple[str, ...]], ...]:
    """Merge a group under `minimum` into the larger adjacent group.

    Adjacent means next to each other in CB, FB, DM, CM, AM, W, ST. A tie
    goes to the earlier group. A group that is still on its own at the end
    is reported alone, even if it is small.
    """
    blocks: list[list[str]] = [[key] for key in GROUP_ORDER if counts.get(key, 0) > 0]

    def size(block: list[str]) -> int:
        return sum(counts[key] for key in block)

    while len(blocks) > 1 and any(size(block) < minimum for block in blocks):
        small = [index for index, block in enumerate(blocks) if size(block) < minimum]
        index = min(small, key=lambda item: (size(blocks[item]), item))
        left = index - 1 if index > 0 else None
        right = index + 1 if index + 1 < len(blocks) else None
        if left is None:
            choice = right
        elif right is None:
            choice = left
        elif size(blocks[right]) > size(blocks[left]):
            choice = right
        else:
            choice = left
        assert choice is not None
        if choice > index:
            blocks[index] = blocks[index] + blocks[choice]
            del blocks[choice]
        else:
            blocks[choice] = blocks[choice] + blocks[index]
            del blocks[index]
    return tuple(("+".join(block), tuple(block)) for block in blocks)


def team_variance(frame: pd.DataFrame, value: str, team: str) -> tuple[float, float]:
    """One-way ANOVA η² and the random-intercept intraclass correlation."""
    usable = frame[[value, team]].dropna()
    y = usable[value].to_numpy(dtype=float)
    labels = usable[team].astype(str).to_numpy()
    if len(y) < 3 or len(set(labels)) < 2:
        return (float("nan"), float("nan"))
    grand = float(y.mean())
    ss_total = float(((y - grand) ** 2).sum())
    if ss_total == 0:
        return (0.0, 0.0)
    ss_between = 0.0
    for label in set(labels):
        part = y[labels == label]
        ss_between += len(part) * (float(part.mean()) - grand) ** 2
    eta = ss_between / ss_total
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fitted = smf.mixedlm(f"{value} ~ 1", usable, groups=usable[team]).fit(
                method="bfgs",
                reml=True,
                disp=False,
            )
        var_team = float(np.asarray(fitted.cov_re).ravel()[0])
        var_within = float(fitted.scale)
        if var_team < 0:
            var_team = 0.0
        denom = var_team + var_within
        icc = var_team / denom if denom > 0 else float("nan")
    except (ValueError, np.linalg.LinAlgError):
        icc = float("nan")
    return eta, icc


def analyse(competition_key: str, root: Path = ROOT) -> AnalysisReport:
    study = load_study()
    connection = duckdb.connect(str(database_path(root)))
    try:
        _run_marts(connection, root / "sql")
        players = _frame(
            connection,
            "SELECT * FROM marts.player_season WHERE competition_key = ?",
            competition_key,
        )
        halves = _frame(
            connection,
            "SELECT * FROM marts.player_halves WHERE competition_key = ?",
            competition_key,
        )
        summary = _frame(
            connection,
            "SELECT * FROM marts.position_summary WHERE competition_key = ?",
            competition_key,
        )
        teams = _frame(
            connection,
            "SELECT * FROM marts.team_rates WHERE competition_key = ?",
            competition_key,
        )
        boxes = _frame(
            connection,
            "SELECT * FROM marts.box_passes WHERE competition_key = ?",
            competition_key,
        )
        credited, missing = _one(
            connection,
            """
            SELECT
                coalesce(sum(chances), 0),
                coalesce(sum(chances) FILTER (WHERE group_key IS NULL), 0)
            FROM marts.player_group_match
            WHERE competition_key = ?
            """,
            [competition_key],
        )
        key_passes = _one(
            connection,
            "SELECT count(*) FROM staging.key_passes WHERE competition_key = ?",
            [competition_key],
        )[0]
        stored = _compute(
            competition_key,
            players,
            halves,
            summary,
            teams,
            boxes,
            draws=study.bootstrap_draws,
            minimum=study.min_players_for_correlation,
            named_floor=study.named_player_floor,
            reception_floor=study.receiver_min_receptions,
        )
        for name, frame in stored.tables.items():
            if name == "position_summary":
                continue
            _replace(connection, name, competition_key, frame)
    finally:
        connection.close()
    text = _render(
        competition_key,
        stored,
        key_passes=int(key_passes),
        credited=int(credited),
        missing=int(missing),
        named_floor=study.named_player_floor,
        reception_floor=study.receiver_min_receptions,
        draws=study.bootstrap_draws,
    )
    return AnalysisReport(text)


@dataclass
class _Stored:
    tables: dict[str, pd.DataFrame]
    counts: dict[str, int]
    merges: tuple[tuple[str, tuple[str, ...]], ...]
    study_players: int
    mixed_players: int


def _compute(
    competition_key: str,
    players: pd.DataFrame,
    halves: pd.DataFrame,
    summary: pd.DataFrame,
    teams: pd.DataFrame,
    boxes: pd.DataFrame,
    *,
    draws: int,
    minimum: int,
    named_floor: int,
    reception_floor: int,
) -> _Stored:
    study_players = players[players["in_study"].astype(bool)]
    counts = {group: int((study_players["primary_group"] == group).sum()) for group in GROUP_ORDER}
    merges = merge_small_groups({key: value for key, value in counts.items() if value}, minimum)
    samples = [("overall", study_players, False)]
    for label, members in merges:
        part = study_players[study_players["primary_group"].isin(members)]
        samples.append((label, part, True))

    correlations: list[dict[str, object]] = []
    reliability: list[dict[str, object]] = []
    prediction: list[dict[str, object]] = []
    for label, sample, position in samples:
        member = _members(label, merges)
        correlations.extend(_agreement(competition_key, label, member, sample, position, draws))
        reliability.extend(
            _reliability(competition_key, label, member, sample, halves, position, draws)
        )
        prediction.extend(
            _prediction(competition_key, label, member, sample, halves, position, draws)
        )

    team_rows = _teams(competition_key, study_players, teams)
    shift_rows = _shifts(competition_key, study_players, counts, minimum, named_floor)
    band_rows, link_rows = _receivers(competition_key, boxes, reception_floor, draws)
    return _Stored(
        tables={
            "position_summary": summary,
            "correlations": pd.DataFrame(correlations),
            "reliability": pd.DataFrame(reliability),
            "prediction": pd.DataFrame(prediction),
            "team_effects": pd.DataFrame(team_rows),
            "rank_shifts": pd.DataFrame(shift_rows),
            "receiver_bands": pd.DataFrame(band_rows),
            "receiver_link": pd.DataFrame(link_rows),
        },
        counts=counts,
        merges=merges,
        study_players=int(len(study_players)),
        mixed_players=int((study_players["primary_group"] == "mixed").sum()),
    )


def _agreement(
    competition_key: str,
    label: str,
    members: str,
    sample: pd.DataFrame,
    position: bool,
    draws: int,
) -> list[dict[str, object]]:
    chance = BY_KEY["chances_created"]
    left = sample[chance.primary_per_90 if position else chance.per_90].to_numpy(dtype=float)
    rows = []
    for key in AGREEMENT:
        metric = BY_KEY[key]
        right = sample[metric.primary_per_90 if position else metric.per_90].to_numpy(dtype=float)
        interval = _finite_interval(left, right, draws)
        rows.append(_interval_row(competition_key, label, members, key, interval))
    return rows


def _reliability(
    competition_key: str,
    label: str,
    members: str,
    sample: pd.DataFrame,
    halves: pd.DataFrame,
    position: bool,
    draws: int,
) -> list[dict[str, object]]:
    paired = _paired(halves, sample["player_id"], "odd_even", "odd", "even", position)
    rows = []
    for key in RELIABILITY:
        if paired.empty:
            interval = Interval(float("nan"), float("nan"), float("nan"), 0)
            corrected = float("nan")
            split_r = float("nan")
        else:
            split = spearman_with_interval(
                paired[f"{key}_left"].to_numpy(dtype=float),
                paired[f"{key}_right"].to_numpy(dtype=float),
                draws=draws,
                seed=SEED,
            )
            split_r = split.rho
            corrected = spearman_brown(split_r)
            resampled = _bootstrap_brown(
                paired[f"{key}_left"].to_numpy(dtype=float),
                paired[f"{key}_right"].to_numpy(dtype=float),
                draws,
            )
            interval = Interval(corrected, resampled[0], resampled[1], split.n)
        rows.append(
            {
                "competition_key": competition_key,
                "group_key": label,
                "merged_from": members,
                "metric": key,
                "split_r": split_r,
                "spearman_brown": corrected,
                "ci_low": interval.ci_low,
                "ci_high": interval.ci_high,
                "n": interval.n,
            }
        )
    return rows


def _prediction(
    competition_key: str,
    label: str,
    members: str,
    sample: pd.DataFrame,
    halves: pd.DataFrame,
    position: bool,
    draws: int,
) -> list[dict[str, object]]:
    paired = _paired(halves, sample["player_id"], "season", "first", "second", position)
    rows = []
    for target in PREDICTION_TARGETS:
        for predictor in PREDICTORS:
            if paired.empty:
                interval = Interval(float("nan"), float("nan"), float("nan"), 0)
            else:
                interval = spearman_with_interval(
                    paired[f"{predictor}_left"].to_numpy(dtype=float),
                    paired[f"{target}_right"].to_numpy(dtype=float),
                    draws=draws,
                    seed=SEED,
                )
            rows.append(
                {
                    "competition_key": competition_key,
                    "group_key": label,
                    "merged_from": members,
                    "predictor": predictor,
                    "target": target,
                    "rho": interval.rho,
                    "ci_low": interval.ci_low,
                    "ci_high": interval.ci_high,
                    "n": interval.n,
                }
            )
    return rows


def _teams(
    competition_key: str,
    players: pd.DataFrame,
    teams: pd.DataFrame,
) -> list[dict[str, object]]:
    frame = players.merge(
        teams[["team_id", "shots_per_possession"]],
        on="team_id",
        how="inner",
    )
    rate = frame["shots_per_possession"].replace(0, np.nan)
    frame["adjusted_chances"] = frame["chances_per_90"] / rate
    columns = {
        "chances_created": "chances_per_90",
        "xa": "xa_per_90",
        "sca": "sca_per_90",
        "xt_added": "xt_per_90",
        "xg_chain": "xg_chain_per_90",
        "xg_buildup": "xg_buildup_per_90",
        "progressive_passes": "progressive_per_90",
        "box_entries": "box_entries_per_90",
        "adjusted_chances": "adjusted_chances",
    }
    rows = []
    for key in TEAM_METRICS:
        eta, icc = team_variance(frame, columns[key], "team_id")
        rows.append(
            {
                "competition_key": competition_key,
                "metric": key,
                "eta_squared": eta,
                "icc": icc,
                "n_players": int(frame[columns[key]].notna().sum()),
                "n_teams": int(frame["team_id"].nunique()),
            }
        )
    return rows


def _shifts(
    competition_key: str,
    players: pd.DataFrame,
    counts: dict[str, int],
    minimum: int,
    named_floor: int,
) -> list[dict[str, object]]:
    rows: list[dict[str, object]] = []
    placed = players[players["primary_group"].isin(GROUP_ORDER)]
    for group in GROUP_ORDER:
        if counts.get(group, 0) < minimum:
            continue
        frame = placed[placed["primary_group"] == group]
        chances = frame["primary_chances_per_90"].to_numpy(dtype=float)
        threat = frame["primary_xt_per_90"].to_numpy(dtype=float)
        expected = frame["primary_xa_per_90"].to_numpy(dtype=float)
        high_chances = np.quantile(chances, 0.75)
        mid_chances = np.quantile(chances, 0.50)
        high_threat = np.quantile(threat, 0.75)
        mid_threat = np.quantile(threat, 0.50)
        high_expected = np.quantile(expected, 0.75)
        mid_expected = np.quantile(expected, 0.50)
        flattered = (chances >= high_chances) & (threat < mid_threat) & (expected < mid_expected)
        hidden = (chances < mid_chances) & (threat >= high_threat) & (expected >= high_expected)
        for kind, mask in (("flattered", flattered), ("hidden", hidden)):
            chosen = frame.iloc[np.flatnonzero(mask)]
            for record in chosen.itertuples(index=False):
                rows.append(
                    {
                        "competition_key": competition_key,
                        "group_key": group,
                        "kind": kind,
                        "player_id": int(record.player_id),
                        "player_name": record.player_name,
                        "team_name": record.team_name,
                        "minutes": float(record.minutes),
                        "chances_per_90": float(record.primary_chances_per_90),
                        "xa_per_90": float(record.primary_xa_per_90),
                        "xt_per_90": float(record.primary_xt_per_90),
                        "named": float(record.minutes) >= named_floor,
                    }
                )
    return rows


def _receivers(
    competition_key: str,
    boxes: pd.DataFrame,
    floor: int,
    draws: int,
) -> tuple[list[dict[str, object]], list[dict[str, object]]]:
    if boxes.empty:
        return [], []
    rated = boxes.groupby("receiver_id", as_index=False).agg(
        receptions=("pass_id", "count"),
        shots=("receiver_shot", "sum"),
        key_passes=("is_key_pass", "sum"),
    )
    rated = rated[rated["receptions"] >= floor].copy()
    if rated.empty:
        return [], [
            {
                "competition_key": competition_key,
                "rho": float("nan"),
                "ci_low": float("nan"),
                "ci_high": float("nan"),
                "n_passes": 0,
                "n_receivers": 0,
            }
        ]
    rated["shot_rate"] = rated["shots"] / rated["receptions"]
    rated["band"] = pd.qcut(
        rated["shot_rate"],
        3,
        labels=["low", "middle", "high"],
        duplicates="drop",
    )
    used = boxes.merge(
        rated[["receiver_id", "receptions", "shots", "shot_rate", "band"]],
        on="receiver_id",
        how="inner",
    )
    leave_one_out = (used["shots"] - used["receiver_shot"].astype(float)) / (used["receptions"] - 1)
    interval = spearman_with_interval(
        leave_one_out.to_numpy(dtype=float),
        used["is_key_pass"].astype(float).to_numpy(),
        draws=draws,
        seed=SEED,
    )
    bands = []
    for band, part in used.groupby("band", observed=True):
        bands.append(
            {
                "competition_key": competition_key,
                "band": str(band),
                "receivers": int(part["receiver_id"].nunique()),
                "passes": int(len(part)),
                "key_pass_rate": float(part["is_key_pass"].mean()),
                "shot_rate": float(part["shot_rate"].mean()),
            }
        )
    link = [
        {
            "competition_key": competition_key,
            "rho": interval.rho,
            "ci_low": interval.ci_low,
            "ci_high": interval.ci_high,
            "n_passes": interval.n,
            "n_receivers": int(rated["receiver_id"].nunique()),
        }
    ]
    return bands, link


def _paired(
    halves: pd.DataFrame,
    player_ids: pd.Series,
    split: str,
    left: str,
    right: str,
    position: bool,
) -> pd.DataFrame:
    kept = halves[halves["player_id"].isin(player_ids) & (halves["split"] == split)]
    sides = {side: _side_rates(kept[kept["side"] == side], position) for side in (left, right)}
    paired = sides[left].merge(sides[right], on="player_id", suffixes=("_left", "_right"))
    return paired[(paired["minutes_left"] > 0) & (paired["minutes_right"] > 0)]


def _side_rates(frame: pd.DataFrame, position: bool) -> pd.DataFrame:
    if frame.empty:
        columns = ["player_id", "minutes", *(metric.key for metric in METRICS)]
        return pd.DataFrame(columns=columns)
    minutes = frame["primary_minutes" if position else "minutes"].to_numpy(dtype=float)
    out = pd.DataFrame({"player_id": frame["player_id"].to_numpy(), "minutes": minutes})
    for metric in METRICS:
        total = frame[metric.primary_total if position else metric.total].to_numpy(dtype=float)
        out[metric.key] = (
            np.divide(total, minutes, out=np.zeros_like(total), where=minutes > 0) * 90
        )
    return out


def _bootstrap_brown(left: np.ndarray, right: np.ndarray, draws: int) -> tuple[float, float]:
    n = len(left)
    rng = np.random.default_rng(SEED)
    index = rng.integers(0, n, size=(draws, n))
    samples = _row_spearman(left[index], right[index])
    corrected = np.full(draws, np.nan)
    usable = np.isfinite(samples) & (samples > -1)
    corrected[usable] = (2 * samples[usable]) / (1 + samples[usable])
    finite = corrected[np.isfinite(corrected)]
    if len(finite) < draws / 2:
        return (float("nan"), float("nan"))
    low, high = np.quantile(finite, [0.025, 0.975])
    return float(low), float(high)


def _finite_interval(left: np.ndarray, right: np.ndarray, draws: int) -> Interval:
    mask = np.isfinite(left) & np.isfinite(right)
    return spearman_with_interval(left[mask], right[mask], draws=draws, seed=SEED)


def _interval_row(
    competition_key: str,
    label: str,
    members: str,
    metric: str,
    interval: Interval,
) -> dict[str, object]:
    return {
        "competition_key": competition_key,
        "group_key": label,
        "merged_from": members,
        "metric": metric,
        "rho": interval.rho,
        "ci_low": interval.ci_low,
        "ci_high": interval.ci_high,
        "n": interval.n,
    }


def _members(label: str, merges: tuple[tuple[str, tuple[str, ...]], ...]) -> str:
    if label == "overall":
        return ""
    for name, members in merges:
        if name == label:
            return ",".join(members)
    return label


def _row_spearman(left: np.ndarray, right: np.ndarray) -> np.ndarray:
    ranked_left = rankdata(left, axis=1, method="average")
    ranked_right = rankdata(right, axis=1, method="average")
    ranked_left = ranked_left - ranked_left.mean(axis=1, keepdims=True)
    ranked_right = ranked_right - ranked_right.mean(axis=1, keepdims=True)
    numerator = (ranked_left * ranked_right).sum(axis=1)
    denominator = np.sqrt(
        (ranked_left * ranked_left).sum(axis=1) * (ranked_right * ranked_right).sum(axis=1)
    )
    return np.divide(
        numerator,
        denominator,
        out=np.full(len(numerator), np.nan),
        where=denominator > 0,
    )


def _render(
    competition_key: str,
    stored: _Stored,
    *,
    key_passes: int,
    credited: int,
    missing: int,
    named_floor: int,
    reception_floor: int,
    draws: int,
) -> str:
    tables = stored.tables
    lines = [
        (
            f"analysis: {competition_key}, {stored.study_players} players with the minutes, "
            f"{stored.mixed_players} mixed and left out of the position splits"
        ),
        ("groups: " + ", ".join(f"{group} {stored.counts.get(group, 0)}" for group in GROUP_ORDER)),
        _merge_line(stored.merges),
        f"chances credited {credited}, key passes {key_passes}, without a spell {missing}",
        f"bootstrap: {draws} player resamples, seed {SEED}",
        "quality, share of chances created in the primary group "
        "(a chance can be more than one of these):",
    ]
    summary = tables["position_summary"].sort_values("group_key")
    for record in summary.itertuples(index=False):
        lines.append(
            "  "
            f"{record.group_key} n={int(record.players)} chances={int(record.chances)} "
            f"dead ball {_pct(record.dead_ball_share)} cross {_pct(record.cross_share)} "
            f"low xG {_pct(record.low_quality_share)} open play {_pct(record.open_play_share)} "
            f"median xA {_num(record.median_chance_xa, 3)} "
            f"median xA per chance {_num(record.median_player_xa_per_chance, 3)}"
        )
    lines.append("coverage, Spearman with chances created per 90:")
    lines.extend(_interval_lines(tables["correlations"], "metric"))
    lines.append("stability, odd matches against even matches, Spearman-Brown:")
    lines.extend(_reliability_lines(tables["reliability"]))
    lines.append("prediction, first half of the season against the second half:")
    lines.extend(_prediction_lines(tables["prediction"]))
    lines.append("dependence, share of player variance that sits between teams:")
    for record in tables["team_effects"].itertuples(index=False):
        lines.append(
            "  "
            f"{record.metric} eta² {_num(record.eta_squared, 3)} "
            f"ICC {_num(record.icc, 3)} "
            f"players {int(record.n_players)} teams {int(record.n_teams)}"
        )
    lines.append(
        "receiver, passes into the box. The shot rate is how often that receiver "
        f"then shoots in the same possession. Receivers with at least {reception_floor}:"
    )
    if len(tables["receiver_link"]):
        link = tables["receiver_link"].iloc[0]
        lines.append(
            "  "
            f"Spearman {_fmt_interval(link.rho, link.ci_low, link.ci_high, int(link.n_passes))} "
            f"receivers {int(link.n_receivers)}"
        )
    for record in tables["receiver_bands"].itertuples(index=False):
        lines.append(
            "  "
            f"{record.band} receivers {int(record.receivers)} passes {int(record.passes)} "
            f"become a key pass {_pct(record.key_pass_rate)} "
            f"mean shot rate {_pct(record.shot_rate)}"
        )
    lines.append(
        "rank shifts, inside the position. Flattered: top quarter of chances created "
        "and below the median on both xT added and xA. Hidden: below the median on "
        f"chances created and in the top quarter on both. Names need {named_floor} minutes:"
    )
    shifts = tables["rank_shifts"]
    if shifts.empty:
        lines.append("  none")
    else:
        for group in GROUP_ORDER:
            for kind in ("flattered", "hidden"):
                part = shifts[(shifts["group_key"] == group) & (shifts["kind"] == kind)]
                named = part[part["named"].astype(bool)]
                if part.empty:
                    continue
                lines.append(
                    f"  {group} {kind}: {len(part)} players, "
                    f"{len(named)} with {named_floor} minutes"
                )
                for record in named.sort_values("chances_per_90", ascending=False).itertuples(
                    index=False
                ):
                    lines.append(
                        "    "
                        f"{record.player_name} ({record.team_name}) "
                        f"{record.chances_per_90:.2f} chances, {record.xa_per_90:.3f} xA, "
                        f"{record.xt_per_90:.3f} xT, {record.minutes:.0f} min"
                    )
    return "\n".join(lines)


def _interval_lines(frame: pd.DataFrame, label: str) -> list[str]:
    lines = []
    if frame.empty:
        return ["  none"]
    for group, part in frame.groupby("group_key", sort=False):
        lines.append(f"  {group}")
        for record in part.itertuples(index=False):
            lines.append(
                f"    {getattr(record, label)} "
                f"{_fmt_interval(record.rho, record.ci_low, record.ci_high, int(record.n))}"
            )
    return lines


def _reliability_lines(frame: pd.DataFrame) -> list[str]:
    lines = []
    if frame.empty:
        return ["  none"]
    for group, part in frame.groupby("group_key", sort=False):
        lines.append(f"  {group}")
        for record in part.itertuples(index=False):
            lines.append(
                f"    {record.metric} split {_num(record.split_r, 2)} corrected "
                + _fmt_interval(
                    record.spearman_brown, record.ci_low, record.ci_high, int(record.n)
                )
            )
    return lines


def _prediction_lines(frame: pd.DataFrame) -> list[str]:
    lines = []
    if frame.empty:
        return ["  none"]
    for (group, target), part in frame.groupby(["group_key", "target"], sort=False):
        lines.append(f"  {group} → second-half {target}")
        for record in part.itertuples(index=False):
            lines.append(
                f"    {record.predictor} "
                f"{_fmt_interval(record.rho, record.ci_low, record.ci_high, int(record.n))}"
            )
    return lines


def _merge_line(merges: tuple[tuple[str, tuple[str, ...]], ...]) -> str:
    stated = [label for label, members in merges if len(members) > 1]
    if not stated:
        return "merges: none, every position has enough players for its own correlation"
    return "merges: " + ", ".join(stated)


def _fmt_interval(rho: float, low: float, high: float, n: int) -> str:
    if not np.isfinite(rho):
        return f"undefined, n={n}"
    return f"{rho:.2f} ({_num(low, 2)}, {_num(high, 2)}), n={n}"


def _pct(value: object) -> str:
    if value is None or not np.isfinite(float(value)):
        return "n/a"
    return f"{float(value):.1%}"


def _num(value: object, digits: int) -> str:
    if value is None or not np.isfinite(float(value)):
        return "n/a"
    return f"{float(value):.{digits}f}"


def _run_marts(connection: duckdb.DuckDBPyConnection, sql_root: Path) -> None:
    for relative in MART_FILES:
        script = (sql_root / relative).read_text(encoding="utf-8")
        for statement in _statements(script):
            connection.execute(statement)


def _one(
    connection: duckdb.DuckDBPyConnection,
    query: str,
    params: list[object],
) -> tuple:
    rows = connection.execute(query, params).fetchall()
    return rows[0]


def _frame(
    connection: duckdb.DuckDBPyConnection,
    query: str,
    competition_key: str,
) -> pd.DataFrame:
    return connection.execute(query, [competition_key]).fetchdf()


def _replace(
    connection: duckdb.DuckDBPyConnection,
    table: str,
    competition_key: str,
    frame: pd.DataFrame,
) -> None:
    if frame.empty or "competition_key" not in frame.columns:
        return
    connection.register("analysis_incoming", frame)
    exists = _one(
        connection,
        """
        SELECT count(*)
        FROM information_schema.tables
        WHERE table_schema = 'marts' AND table_name = ?
        """,
        [table],
    )[0]
    if not exists:
        connection.execute(f"CREATE TABLE marts.{table} AS SELECT * FROM analysis_incoming")
    else:
        connection.execute(
            f"DELETE FROM marts.{table} WHERE competition_key = ?",
            [competition_key],
        )
        columns = ", ".join(frame.columns)
        connection.execute(
            f"INSERT INTO marts.{table} ({columns}) SELECT {columns} FROM analysis_incoming"
        )
    connection.unregister("analysis_incoming")
