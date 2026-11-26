import duckdb

from chances_created.config import database_path
from tests.harness import build, event, lineup, period_markers, spell


def test_xg_chain_is_once_per_player_and_buildup_drops_the_last_links(tmp_path) -> None:
    events = period_markers(1) + [
        event(id="build-1", index=10, player_id=1, player="Builder", possession=1),
        event(id="build-2", index=11, player_id=1, player="Builder", possession=1),
        event(
            id="key",
            index=12,
            player_id=2,
            player="Passer",
            possession=1,
            pass_shot_assist=True,
            pass_assisted_shot_id="shot",
        ),
        event(
            id="shot",
            index=13,
            type="Shot",
            player_id=3,
            player="Shooter",
            possession=1,
            shot_statsbomb_xg=0.3,
            shot_key_pass_id="key",
        ),
        event(id="home-touch", index=20, player_id=1, player="Builder", possession=4),
        event(
            id="other-shot",
            index=21,
            type="Shot",
            player_id=4,
            player="Poacher",
            team="Norwich",
            team_id=2,
            possession=4,
            shot_statsbomb_xg=0.2,
        ),
    ]
    lineups = [lineup(99, [spell("Right Back", "00:00", None, 1, None)], name="Unused")]
    build(tmp_path, events, lineups)
    connection = duckdb.connect(str(database_path(tmp_path)))
    try:
        rows = connection.execute(
            """
            SELECT player_name, xg_chain, xg_buildup
            FROM staging.xg_chain
            WHERE possession = 1
            ORDER BY player_name
            """
        ).fetchall()
        poacher = connection.execute(
            """
            SELECT player_name, xg_chain
            FROM staging.xg_chain
            WHERE possession = 4
            ORDER BY player_name
            """
        ).fetchall()
        gap = connection.execute("SELECT max(gap) FROM staging.xg_chain_audit").fetchone()[0]
    finally:
        connection.close()
    assert rows == [
        ("Builder", 0.3, 0.3),
        ("Passer", 0.3, 0.0),
        ("Shooter", 0.3, 0.0),
    ]
    assert poacher == [("Poacher", 0.2)]
    assert gap == 0
