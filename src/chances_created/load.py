"""Load the parquet cache into DuckDB raw tables. Full rebuild of one competition, no HTTP."""

from dataclasses import dataclass
from pathlib import Path

import duckdb

from chances_created.config import database_path, events_dir, frames_dir, lineups_dir, matches_path


@dataclass(frozen=True)
class LoadResult:
    match_count: int
    event_count: int
    lineup_count: int
    frame_count: int
    database: Path


def load_raw(competition_key: str, root: Path) -> LoadResult:
    matches_file = matches_path(root, competition_key)
    event_folder = events_dir(root, competition_key)
    lineup_folder = lineups_dir(root, competition_key)
    if not matches_file.exists():
        raise FileNotFoundError(f"missing matches cache: {matches_file}")
    if not any(event_folder.glob("*.parquet")):
        raise FileNotFoundError(f"missing event cache: {event_folder}")
    if not any(lineup_folder.glob("*.parquet")):
        raise FileNotFoundError(f"missing lineup cache: {lineup_folder}")

    database = database_path(root)
    database.parent.mkdir(parents=True, exist_ok=True)
    key_sql = competition_key.replace("'", "''")
    connection = duckdb.connect(str(database))
    try:
        connection.execute("CREATE SCHEMA IF NOT EXISTS raw")
        _replace_competition(
            connection,
            "matches",
            "SELECT *, "
            f"'{key_sql}' AS competition_key FROM read_parquet('{_sql_path(matches_file)}')",
        )
        _replace_competition(
            connection,
            "events",
            "SELECT *, "
            f"'{key_sql}' AS competition_key FROM read_parquet("
            f"'{_sql_path(event_folder / '*.parquet')}', union_by_name=true)",
        )
        _replace_competition(
            connection,
            "lineups",
            "SELECT *, "
            f"'{key_sql}' AS competition_key FROM read_parquet("
            f"'{_sql_path(lineup_folder / '*.parquet')}', union_by_name=true)",
        )
        frame_folder = frames_dir(root, competition_key)
        frame_files = sorted(frame_folder.glob("*.parquet")) if frame_folder.exists() else []
        if frame_files:
            _replace_competition(
                connection,
                "freeze_frames",
                "SELECT *, "
                f"'{key_sql}' AS competition_key FROM read_parquet("
                f"'{_sql_path(frame_folder / '*.parquet')}', union_by_name=true)",
            )
        frame_count = 0
        if _table_exists(connection, "freeze_frames"):
            frame_count = connection.execute(
                "SELECT count(*) FROM raw.freeze_frames WHERE competition_key = ?",
                [competition_key],
            ).fetchone()[0]
        match_count, event_count, lineup_count = connection.execute(
            """
            SELECT
                (SELECT count(*) FROM raw.matches WHERE competition_key = ?),
                (SELECT count(*) FROM raw.events WHERE competition_key = ?),
                (SELECT count(*) FROM raw.lineups WHERE competition_key = ?)
            """,
            [competition_key, competition_key, competition_key],
        ).fetchone()
    finally:
        connection.close()
    return LoadResult(
        match_count=int(match_count),
        event_count=int(event_count),
        lineup_count=int(lineup_count),
        frame_count=int(frame_count),
        database=database,
    )


def _replace_competition(
    connection: duckdb.DuckDBPyConnection, table: str, select_sql: str
) -> None:
    """Replace one competition's rows and keep every other competition in the same table."""
    incoming = f"incoming_{table}"
    connection.execute(f"CREATE OR REPLACE TEMP TABLE {incoming} AS {select_sql}")
    if not _table_exists(connection, table):
        connection.execute(f"CREATE TABLE raw.{table} AS SELECT * FROM {incoming}")
        return
    connection.execute(
        f"""
        CREATE OR REPLACE TABLE raw.{table} AS
        SELECT * FROM (
            SELECT * FROM raw.{table}
            WHERE match_id NOT IN (SELECT match_id FROM {incoming})
            UNION ALL BY NAME
            SELECT * FROM {incoming}
        )
        """
    )


def _table_exists(connection: duckdb.DuckDBPyConnection, table: str) -> bool:
    row = connection.execute(
        """
        SELECT count(*)
        FROM information_schema.tables
        WHERE table_schema = 'raw' AND table_name = ?
        """,
        [table],
    ).fetchone()
    return int(row[0]) > 0


def _sql_path(path: Path) -> str:
    return path.resolve().as_posix().replace("'", "''")
