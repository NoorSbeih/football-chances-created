"""Prefect flow: extract the parquet cache, load DuckDB, and print the raw checks."""

import sys
from pathlib import Path

from prefect import flow, task

from chances_created.analysis import analyse
from chances_created.config import ROOT, ConfigError, get_competition
from chances_created.export import export_competition
from chances_created.extract import extract_competition
from chances_created.frames import write_frames
from chances_created.inspect import connect, key_pass_link
from chances_created.load import load_raw
from chances_created.transform import format_summary, transform
from chances_created.xt import fit_competition


@task(name="extract")
def extract_task(
    competition_key: str, competition_id: int, season_id: int, frames: bool = False
) -> dict:
    result = extract_competition(
        competition_key=competition_key,
        competition_id=competition_id,
        season_id=season_id,
        root=ROOT,
        frames=frames,
    )
    return {
        "match_count": result.match_count,
        "matches_http": result.matches_http,
        "event_http_fetches": result.event_http_fetches,
        "lineup_http_fetches": result.lineup_http_fetches,
        "frame_http_fetches": result.frame_http_fetches,
        "from_cache": result.from_cache,
    }


@task(name="load")
def load_task(competition_key: str) -> dict:
    result = load_raw(competition_key, ROOT)
    relative: Path | str = result.database
    try:
        relative = result.database.relative_to(ROOT)
    except ValueError:
        relative = result.database
    return {
        "match_count": result.match_count,
        "event_count": result.event_count,
        "lineup_count": result.lineup_count,
        "frame_count": result.frame_count,
        "database": Path(relative).as_posix(),
    }


@task(name="inspect")
def inspect_task(competition_key: str) -> dict:
    connection = connect(ROOT)
    try:
        link = key_pass_link(connection, competition_key)
    finally:
        connection.close()
    return {
        "key_passes": link.key_passes,
        "shots_with_key_pass": link.shots_with_key_pass,
        "one_to_one": link.one_to_one,
        "shots_missing_key_pass": link.shots_missing_key_pass,
        "key_passes_missing_shot": link.key_passes_missing_shot,
        "assisted_shot_mismatches": link.assisted_shot_mismatches,
        "penalty_links": link.penalty_links,
    }


@task(name="transform")
def transform_task(competition_key: str) -> dict:
    summary = transform(competition_key, ROOT)
    return {
        "text": format_summary(summary),
        "penalty_links": summary.penalty_links,
        "unexplained_gaps": len(summary.unexplained_gaps),
        "xg_chain_gaps": summary.xg_chain_gaps,
    }


@task(name="expected-threat")
def xt_task(competition_key: str) -> dict:
    report = fit_competition(competition_key, ROOT)
    return {
        "text": report.text,
        "converged": report.converged,
        "rises": report.rises,
        "centre_higher": report.centre_higher,
        "within_ten_percent": report.within_ten_percent,
    }


@task(name="analyse")
def analyse_task(competition_key: str) -> dict:
    report = analyse(competition_key, ROOT)
    return {"text": report.text}


@task(name="export")
def export_task(competition_key: str) -> dict:
    result = export_competition(competition_key, ROOT)
    return {"text": result.text}


@flow(name="chances-created-build")
def build_flow(competition: str = "pl2015") -> None:
    try:
        spec = get_competition(competition)
    except ConfigError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(2) from exc
    extracted = extract_task(spec.key, spec.competition_id, spec.season_id, spec.frames)
    loaded = load_task(spec.key)
    report = inspect_task(spec.key)
    if not report["one_to_one"]:
        raise SystemExit("key-pass link is not one-to-one")
    built = transform_task(spec.key)
    frames = write_frames(ROOT)
    threat = xt_task(spec.key)
    cache = "cache hit, skipped HTTP" if extracted["from_cache"] else "fetched from StatsBomb"
    print(
        f"competition: {spec.key} ({spec.name}, id {spec.competition_id}, season {spec.season_id})"
    )
    print(
        f"extract: {cache}, {extracted['match_count']} matches, "
        f"{extracted['event_http_fetches']} event files, "
        f"{extracted['lineup_http_fetches']} lineup files, "
        f"{extracted['frame_http_fetches']} freeze-frame files"
    )
    print(f"raw.matches: {loaded['match_count']}")
    print(f"raw.events: {loaded['event_count']}")
    print(f"raw.lineups: {loaded['lineup_count']}")
    print(f"raw.freeze_frames: {loaded['frame_count']}")
    print(f"duckdb: {loaded['database']}")
    print(
        "key-pass link: one-to-one, "
        f"{report['key_passes']} key passes, "
        f"{report['shots_with_key_pass']} shots with a key pass"
    )
    print(built["text"])
    if frames is not None:
        print(frames.text)
    print(threat["text"])
    if built["penalty_links"]:
        raise SystemExit("a key pass links to a penalty")
    if built["unexplained_gaps"]:
        raise SystemExit("team minutes are not 11 times the match length")
    if built["xg_chain_gaps"]:
        raise SystemExit("xGChain credited to the shooters does not equal shot xG")
    if not threat["converged"]:
        raise SystemExit("expected threat did not converge")
    if not threat["rises"]:
        raise SystemExit("expected threat does not rise toward the goal")
    if not threat["centre_higher"]:
        raise SystemExit("expected threat is not higher in the centre than on the wings")
    analysed = analyse_task(spec.key)
    print(analysed["text"])
    exported = export_task(spec.key)
    print(exported["text"])
