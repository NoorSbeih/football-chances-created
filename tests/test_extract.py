from pathlib import Path

import pandas as pd
import pytest

from chances_created.extract import cache_is_complete, extract_competition, flatten_lineups


def _matches() -> pd.DataFrame:
    return pd.DataFrame({"match_id": [11, 12], "home_team": ["Arsenal", "Chelsea"]})


def _events(match_id: int) -> pd.DataFrame:
    return pd.DataFrame(
        {
            "match_id": [match_id],
            "id": [f"pass-{match_id}"],
            "type": ["Pass"],
            "location": [[61.0, 40.1]],
            "pass_shot_assist": [True],
            "pass_end_location": [[88.0, 30.0]],
        }
    )


def _lineups(match_id: int) -> pd.DataFrame:
    return flatten_lineups(
        {
            1: {
                "team_name": "Arsenal",
                "lineup": [
                    {
                        "player_id": 7,
                        "player_name": "A Player",
                        "country": {"name": "England"},
                        "positions": [
                            {
                                "position": "Right Back",
                                "from": "00:00",
                                "to": None,
                                "from_period": 1,
                                "to_period": None,
                            }
                        ],
                    }
                ],
            }
        },
        match_id,
    )


def test_second_extract_skips_http(tmp_path: Path) -> None:
    calls: list[tuple] = []

    def matches(competition_id: int, season_id: int) -> pd.DataFrame:
        calls.append(("matches", competition_id, season_id))
        return _matches()

    def events(match_id: int) -> pd.DataFrame:
        calls.append(("events", match_id))
        return _events(match_id)

    def lineups(match_id: int) -> pd.DataFrame:
        calls.append(("lineups", match_id))
        return _lineups(match_id)

    first = extract_competition(
        competition_key="pl2015",
        competition_id=2,
        season_id=27,
        root=tmp_path,
        matches_fetcher=matches,
        events_fetcher=events,
        lineups_fetcher=lineups,
        workers=2,
    )
    assert first.from_cache is False
    assert first.event_http_fetches == 2
    assert first.lineup_http_fetches == 2

    calls.clear()
    second = extract_competition(
        competition_key="pl2015",
        competition_id=2,
        season_id=27,
        root=tmp_path,
        matches_fetcher=matches,
        events_fetcher=events,
        lineups_fetcher=lineups,
    )
    assert calls == []
    assert second.from_cache is True
    assert cache_is_complete(tmp_path, "pl2015")


def test_partial_cache_fetches_only_the_missing_lineup(tmp_path: Path) -> None:
    extract_competition(
        competition_key="pl2015",
        competition_id=2,
        season_id=27,
        root=tmp_path,
        matches_fetcher=lambda *_: _matches(),
        events_fetcher=_events,
        lineups_fetcher=_lineups,
    )
    (tmp_path / "data" / "raw" / "pl2015" / "lineups" / "12.parquet").unlink()
    calls: list[str] = []

    def lineups(match_id: int) -> pd.DataFrame:
        calls.append(f"lineups-{match_id}")
        return _lineups(match_id)

    result = extract_competition(
        competition_key="pl2015",
        competition_id=2,
        season_id=27,
        root=tmp_path,
        matches_fetcher=lambda *_: pytest.fail("matches HTTP should not run"),
        events_fetcher=lambda *_: pytest.fail("events HTTP should not run"),
        lineups_fetcher=lineups,
    )
    assert calls == ["lineups-12"]
    assert result.event_http_fetches == 0
    assert result.lineup_http_fetches == 1


def test_flatten_lineups_keeps_the_team_and_the_spell() -> None:
    frame = _lineups(11)
    assert frame.loc[0, "team_name"] == "Arsenal"
    assert frame.loc[0, "team_id"] == 1
    assert frame.loc[0, "country"] == "England"
    assert frame.loc[0, "positions"][0]["position"] == "Right Back"
