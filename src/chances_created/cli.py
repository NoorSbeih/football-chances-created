"""Command-line entry point."""

import argparse
import sys

from chances_created.config import ConfigError, get_competition


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="chances-created",
        description="Test whether chances created describes creativity.",
    )
    sub = parser.add_subparsers(dest="command")
    build = sub.add_parser(
        "build",
        help="Extract, load, and check one competition. Later phases extend this.",
    )
    build.add_argument(
        "--competition",
        default="pl2015",
        help="Competition key from config/competitions.yaml (default: pl2015).",
    )
    args = parser.parse_args(argv)
    if args.command == "build":
        try:
            get_competition(args.competition)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc
        from chances_created.flows import build_flow

        build_flow(competition=args.competition)
        return
    parser.print_help()


if __name__ == "__main__":
    main()
