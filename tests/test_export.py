import json
from pathlib import Path

import duckdb
import pandas as pd
import pytest

from chances_created.export import ExportError, export_competition


def test_export_missing_warehouse(tmp_path: Path) -> None:
    with pytest.raises(ExportError, match="No warehouse"):
        export_competition("pl2015", tmp_path)


def test_export_writes_profiles_and_keeps_the_other_sample(tmp_path: Path) -> None:
    _warehouse(tmp_path)
    study_path = tmp_path / "web" / "public" / "data" / "study.json"
    study_path.parent.mkdir(parents=True)
    study_path.write_text(
        json.dumps({"samples": {"wsl2020": {"key": "wsl2020", "name": "WSL"}}}) + "\n",
        encoding="utf-8",
    )
    stale = tmp_path / "web" / "public" / "data" / "players" / "pl2015" / "99.json"
    stale.parent.mkdir(parents=True)
    stale.write_text("{}\n", encoding="utf-8")

    result = export_competition("pl2015", tmp_path)

    document = json.loads(study_path.read_text(encoding="utf-8"))
    assert set(document["samples"]) == {"pl2015", "wsl2020"}
    sample = document["samples"]["pl2015"]
    assert sample["players_in_study"] == 5
    assert sample["mixed"] == 1
    assert sample["groups"][0]["key"] == "FB"
    assert sample["team_effects"][0]["icc"] is None
    assert sample["receiver"]["bands"][0]["band"] == "low"
    assert result.player_count == 2
    assert result.position_count == 1

    position = json.loads(
        (tmp_path / "web" / "public" / "data" / "positions" / "pl2015" / "FB.json").read_text(
            encoding="utf-8"
        )
    )
    assert [player["id"] for player in position["players"]] == [1, 2, 3, 4]
    assert [player["profile"] for player in position["players"]] == [True, True, False, False]

    profile = json.loads(
        (tmp_path / "web" / "public" / "data" / "players" / "pl2015" / "1.json").read_text(
            encoding="utf-8"
        )
    )
    by_key = {bar["key"]: bar["percentile"] for bar in profile["bars"]}
    assert by_key == {
        "xg_buildup": 100,
        "progressive_passes": 25,
        "box_entries": 50,
        "chances_created": 75,
    }
    assert profile["peers"] == 4
    assert not (tmp_path / "web" / "public" / "data" / "players" / "pl2015" / "99.json").exists()
    assert not (tmp_path / "web" / "public" / "data" / "players" / "pl2015" / "3.json").exists()


def _warehouse(root: Path) -> None:
    players = pd.DataFrame(
        [
            _player(1, "Ada One", 2000, "FB", True, 0.4, 0.1, 0.2, 0.3),
            _player(2, "Bea Two", 1600, "FB", True, 0.3, 0.2, 0.1, 0.4),
            _player(3, "Cid Three", 1400, "FB", True, 0.2, 0.3, 0.4, 0.1),
            _player(4, "Dee Four", 1000, "FB", True, 0.1, 0.4, 0.3, 0.2),
            _player(8, "Short", 500, "FB", False, 0.9, 0.9, 0.9, 0.9),
            _player(9, "Mixed", 2000, "mixed", True, 0.5, 0.5, 0.5, 0.5),
        ]
    )
    summary = pd.DataFrame(
        [
            {
                "competition_key": "pl2015",
                "group_key": "FB",
                "players": 4,
                "chances": 40,
                "dead_ball_share": 0.1,
                "cross_share": 0.4,
                "low_quality_share": 0.2,
                "open_play_share": 0.5,
                "median_chance_xa": 0.06,
            }
        ]
    )
    correlations = pd.DataFrame(
        [
            {
                "competition_key": "pl2015",
                "group_key": "overall",
                "merged_from": "",
                "metric": "xa",
                "rho": 0.93,
                "ci_low": 0.9,
                "ci_high": 0.95,
                "n": 6,
            }
        ]
    )
    reliability = correlations.rename(columns={"metric": "metric", "rho": "spearman_brown"}).assign(
        split_r=0.8
    )
    prediction = pd.DataFrame(
        [
            {
                "competition_key": "pl2015",
                "group_key": "overall",
                "merged_from": "",
                "predictor": "chances_created",
                "target": "xa",
                "rho": 0.7,
                "ci_low": 0.6,
                "ci_high": 0.8,
                "n": 6,
            }
        ]
    )
    teams = pd.DataFrame(
        [
            {
                "competition_key": "pl2015",
                "metric": "chances_created",
                "eta_squared": 0.05,
                "icc": float("nan"),
                "n_players": 6,
                "n_teams": 2,
            }
        ]
    )
    bands = pd.DataFrame(
        [
            {
                "competition_key": "pl2015",
                "band": "high",
                "receivers": 1,
                "passes": 10,
                "key_pass_rate": 0.5,
                "shot_rate": 0.5,
            },
            {
                "competition_key": "pl2015",
                "band": "low",
                "receivers": 1,
                "passes": 10,
                "key_pass_rate": 0.2,
                "shot_rate": 0.2,
            },
        ]
    )
    link = pd.DataFrame(
        [
            {
                "competition_key": "pl2015",
                "rho": 0.2,
                "ci_low": 0.1,
                "ci_high": 0.3,
                "n_passes": 20,
                "n_receivers": 2,
            }
        ]
    )
    path = root / "data" / "chances_created.duckdb"
    path.parent.mkdir(parents=True)
    connection = duckdb.connect(str(path))
    try:
        connection.execute("CREATE SCHEMA marts")
        for name, frame in (
            ("player_season", players),
            ("position_summary", summary),
            ("correlations", correlations),
            ("reliability", reliability),
            ("prediction", prediction),
            ("team_effects", teams),
            ("receiver_bands", bands),
            ("receiver_link", link),
        ):
            connection.register("incoming", frame)
            connection.execute(f"CREATE TABLE marts.{name} AS SELECT * FROM incoming")
            connection.unregister("incoming")
    finally:
        connection.close()


def _player(
    player_id: int,
    name: str,
    minutes: float,
    group: str,
    in_study: bool,
    buildup: float,
    progressive: float,
    entries: float,
    chances: float,
) -> dict:
    return {
        "competition_key": "pl2015",
        "player_id": player_id,
        "player_name": name,
        "team_name": "Club",
        "minutes": minutes,
        "primary_minutes": minutes,
        "primary_group": group,
        "in_study": in_study,
        "primary_chances_per_90": chances,
        "primary_xt_per_90": chances / 10,
        "primary_xa_per_90": chances / 20,
        "primary_xg_buildup_per_90": buildup,
        "primary_progressive_per_90": progressive,
        "primary_box_entries_per_90": entries,
    }
