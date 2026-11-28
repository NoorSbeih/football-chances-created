"""Run the warehouse SQL in order. Full rebuild from raw tables."""

from dataclasses import dataclass
from pathlib import Path

import duckdb

from chances_created.config import (
    ROOT,
    ConfigError,
    database_path,
    load_position_groups,
    load_study,
)

SQL_FILES = (
    "staging/01_events.sql",
    "staging/02_minutes.sql",
    "staging/03_key_passes.sql",
    "staging/04_sca.sql",
    "staging/05_possessions.sql",
    "staging/06_progressions.sql",
    "staging/07_pass_frames.sql",
)


@dataclass(frozen=True)
class TeamGap:
    match_id: int
    team_name: str
    minutes: float
    expected_minutes: float
    gap_minutes: float
    dismissal: bool


@dataclass(frozen=True)
class ChanceRate:
    player_name: str
    team_name: str
    primary_group: str
    minutes: float
    chances: int
    per_90: float
    dead_ball_share: float
    low_quality_share: float


@dataclass(frozen=True)
class TransformSummary:
    key_passes: int
    penalty_links: int
    team_matches: int
    unexplained_gaps: tuple[TeamGap, ...]
    excepted_gaps: tuple[TeamGap, ...]
    sca: int
    progressive_passes: int
    box_entries: int
    xg_chain_gaps: int
    top_chances: tuple[ChanceRate, ...]


def apply_definitions(connection: duckdb.DuckDBPyConnection) -> None:
    study = load_study()
    connection.execute("CREATE SCHEMA IF NOT EXISTS staging")
    connection.execute(
        """
        CREATE OR REPLACE TABLE staging.thresholds AS
        SELECT
            ?::DOUBLE AS low_quality_xg,
            ?::DOUBLE AS minutes_floor,
            ?::DOUBLE AS primary_share,
            ?::DOUBLE AS named_player_floor,
            ?::DOUBLE AS progressive_remaining_share,
            ?::INTEGER AS sca_actions_before_shot,
            ?::BOOLEAN AS sca_count_carries,
            ?::DOUBLE AS pitch_length,
            ?::DOUBLE AS pitch_width,
            ?::INTEGER AS line_break_defenders,
            ?::DOUBLE AS final_third_x
        """,
        [
            study.low_quality_xg,
            study.minutes_floor,
            study.primary_share,
            study.named_player_floor,
            study.progressive_remaining_share,
            study.sca_actions_before_shot,
            study.sca_count_carries,
            study.xt_pitch_length,
            study.xt_pitch_width,
            study.line_break_defenders,
            study.final_third_x,
        ],
    )
    connection.execute("CREATE OR REPLACE TABLE staging.dead_ball_types (pass_type VARCHAR)")
    connection.executemany(
        "INSERT INTO staging.dead_ball_types VALUES (?)",
        [(pass_type,) for pass_type in study.dead_ball_types],
    )
    connection.execute(
        """
        CREATE OR REPLACE TABLE staging.position_groups (
            position_name VARCHAR,
            group_key VARCHAR,
            excluded BOOLEAN
        )
        """
    )
    connection.executemany(
        "INSERT INTO staging.position_groups VALUES (?, ?, ?)",
        [
            (position, group.key, group.excluded)
            for group in load_position_groups()
            for position in group.positions
        ],
    )


def run_sql(connection: duckdb.DuckDBPyConnection, sql_root: Path) -> None:
    for relative in SQL_FILES:
        if relative.endswith("07_pass_frames.sql") and not _freeze_frames_exist(connection):
            _empty_pass_frames(connection)
            continue
        script = (sql_root / relative).read_text(encoding="utf-8")
        for statement in _statements(script):
            connection.execute(statement)


def _freeze_frames_exist(connection: duckdb.DuckDBPyConnection) -> bool:
    row = connection.execute(
        """
        SELECT count(*)
        FROM information_schema.tables
        WHERE table_schema = 'raw' AND table_name = 'freeze_frames'
        """
    ).fetchone()
    return int(row[0]) > 0


def _empty_pass_frames(connection: duckdb.DuckDBPyConnection) -> None:
    connection.execute(
        """
        CREATE OR REPLACE TABLE staging.pass_frames (
            competition_key VARCHAR,
            match_id BIGINT,
            pass_id VARCHAR,
            player_id BIGINT,
            group_key VARCHAR,
            excluded BOOLEAN,
            start_x DOUBLE,
            start_y DOUBLE,
            end_x DOUBLE,
            end_y DOUBLE,
            defenders_bypassed INTEGER,
            receiver_space DOUBLE,
            visible_opponents INTEGER,
            is_key_pass BOOLEAN,
            final_third BOOLEAN,
            line_breaking BOOLEAN
        )
        """
    )
    connection.execute(
        """
        CREATE OR REPLACE TABLE staging.pass_frame_coverage (
            competition_key VARCHAR,
            completed_passes BIGINT,
            framed_passes BIGINT
        )
        """
    )


def transform(
    competition_key: str,
    root: Path = ROOT,
    sql_root: Path | None = None,
) -> TransformSummary:
    sql_dir = sql_root or (ROOT / "sql")
    connection = duckdb.connect(str(database_path(root)))
    try:
        apply_definitions(connection)
        run_sql(connection, sql_dir)
        unknown = connection.execute(
            """
            SELECT DISTINCT position_name
            FROM staging.player_spells
            WHERE group_key IS NULL
            ORDER BY 1
            """
        ).fetchall()
        if unknown:
            names = ", ".join(row[0] for row in unknown)
            raise ConfigError(f"Unmapped position names: {names}")
        return _summarize(connection, competition_key)
    finally:
        connection.close()


def format_summary(summary: TransformSummary) -> str:
    lines = [
        f"key passes: {summary.key_passes}, penalty links: {summary.penalty_links}",
        (
            f"team-matches: {summary.team_matches}, "
            f"over a minute: {len(summary.unexplained_gaps) + len(summary.excepted_gaps)}, "
            f"sent off or retired: {len(summary.excepted_gaps)}"
        ),
    ]
    for gap in summary.unexplained_gaps:
        lines.append(
            f"  minutes gap match {gap.match_id} {gap.team_name}: "
            f"{gap.minutes:.1f} against {gap.expected_minutes:.1f}"
        )
    lines.append(
        f"chain: {summary.sca} shot-creating actions, "
        f"{summary.progressive_passes} progressive passes, "
        f"{summary.box_entries} box entries"
    )
    if summary.xg_chain_gaps:
        lines.append(f"xGChain differs from shot xG on {summary.xg_chain_gaps} matches")
    else:
        lines.append("xGChain credited to the shooters equals shot xG on every match")
    lines.append("top 20 chances created per 90, 900 minutes or more:")
    if not summary.top_chances:
        lines.append("  none")
    for rank, row in enumerate(summary.top_chances, start=1):
        lines.append(
            f"  {rank:2}. {row.player_name} ({row.team_name}, {row.primary_group}) "
            f"{row.per_90:.2f} per 90, n={row.chances}, {row.minutes:.0f} min, "
            f"dead ball {row.dead_ball_share:.0%}, low xG {row.low_quality_share:.0%}"
        )
    return "\n".join(lines)


def _summarize(connection: duckdb.DuckDBPyConnection, competition_key: str) -> TransformSummary:
    key_passes = connection.execute(
        "SELECT count(*) FROM staging.key_passes WHERE competition_key = ?",
        [competition_key],
    ).fetchone()[0]
    penalty_links = connection.execute(
        """
        SELECT coalesce(sum(penalty_links), 0)
        FROM staging.key_pass_audit
        WHERE competition_key = ?
        """,
        [competition_key],
    ).fetchone()[0]
    team_matches = connection.execute(
        "SELECT count(*) FROM staging.team_minutes WHERE competition_key = ?",
        [competition_key],
    ).fetchone()[0]
    sca = connection.execute(
        "SELECT count(*) FROM staging.sca WHERE competition_key = ?",
        [competition_key],
    ).fetchone()[0]
    progressive_passes = connection.execute(
        "SELECT count(*) FROM staging.progressive_passes WHERE competition_key = ?",
        [competition_key],
    ).fetchone()[0]
    box_entries = connection.execute(
        "SELECT count(*) FROM staging.box_entries WHERE competition_key = ?",
        [competition_key],
    ).fetchone()[0]
    xg_chain_gaps = connection.execute(
        """
        SELECT count(*)
        FROM staging.xg_chain_audit
        WHERE competition_key = ? AND gap > 0.0001
        """,
        [competition_key],
    ).fetchone()[0]
    gap_rows = connection.execute(
        """
        SELECT match_id, team_name, minutes, expected_minutes, gap_minutes, dismissal
        FROM staging.team_minutes
        WHERE competition_key = ? AND gap_minutes > 1
        ORDER BY gap_minutes DESC, match_id, team_name
        """,
        [competition_key],
    ).fetchall()
    gaps = tuple(
        TeamGap(
            match_id=int(match_id),
            team_name=str(team_name),
            minutes=float(minutes),
            expected_minutes=float(expected),
            gap_minutes=float(gap),
            dismissal=bool(dismissal),
        )
        for match_id, team_name, minutes, expected, gap, dismissal in gap_rows
    )
    chance_rows = connection.execute(
        """
        WITH club_minutes AS (
            SELECT competition_key, player_id, team_name, sum(minutes) AS minutes
            FROM staging.player_minutes
            WHERE NOT excluded
            GROUP BY 1, 2, 3
        ),
        club AS (
            SELECT
                competition_key,
                player_id,
                team_name,
                row_number() OVER (
                    PARTITION BY competition_key, player_id
                    ORDER BY minutes DESC, team_name
                ) AS club_rank
            FROM club_minutes
        )
        SELECT
            players.player_name,
            club.team_name,
            players.primary_group,
            players.total_minutes,
            count(keys.pass_id) AS chances,
            count(keys.pass_id) / (players.total_minutes / 90.0) AS per_90,
            count(keys.pass_id) FILTER (WHERE keys.dead_ball)::DOUBLE
                / count(keys.pass_id) AS dead_ball_share,
            count(keys.pass_id) FILTER (WHERE keys.low_quality)::DOUBLE
                / count(keys.pass_id) AS low_quality_share
        FROM staging.player_primary AS players
        INNER JOIN club
            ON club.competition_key = players.competition_key
            AND club.player_id = players.player_id
            AND club.club_rank = 1
        INNER JOIN staging.key_passes AS keys
            ON keys.competition_key = players.competition_key
            AND keys.passer_id = players.player_id
        WHERE players.competition_key = ?
            AND players.in_study
        GROUP BY
            players.player_id,
            players.player_name,
            club.team_name,
            players.primary_group,
            players.total_minutes
        ORDER BY per_90 DESC, chances DESC, players.player_name
        LIMIT 20
        """,
        [competition_key],
    ).fetchall()
    return TransformSummary(
        key_passes=int(key_passes),
        penalty_links=int(penalty_links),
        team_matches=int(team_matches),
        unexplained_gaps=tuple(gap for gap in gaps if not gap.dismissal),
        excepted_gaps=tuple(gap for gap in gaps if gap.dismissal),
        sca=int(sca),
        progressive_passes=int(progressive_passes),
        box_entries=int(box_entries),
        xg_chain_gaps=int(xg_chain_gaps),
        top_chances=tuple(
            ChanceRate(
                player_name=str(name),
                team_name=str(team),
                primary_group=str(group),
                minutes=float(minutes),
                chances=int(chances),
                per_90=float(per_90),
                dead_ball_share=float(dead_share),
                low_quality_share=float(low_share),
            )
            for name, team, group, minutes, chances, per_90, dead_share, low_share in chance_rows
        ),
    )


def _statements(script: str) -> list[str]:
    chunks: list[str] = []
    buffer: list[str] = []
    for line in script.splitlines():
        buffer.append(line)
        if line.strip().endswith(";"):
            text = "\n".join(buffer).strip()
            if text.rstrip(";").strip():
                chunks.append(text)
            buffer = []
    tail = "\n".join(buffer).strip()
    if tail:
        chunks.append(tail)
    return chunks
