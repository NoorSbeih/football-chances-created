"""Command-line entry point. The pipeline itself starts in Phase 1."""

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
        help="Extract, load, transform, fit xT, analyse, and export a competition.",
    )
    build.add_argument(
        "--competition",
        default="pl2015",
        help="Competition key from config/competitions.yaml (default: pl2015).",
    )
    args = parser.parse_args(argv)
    if args.command == "build":
        try:
            spec = get_competition(args.competition)
        except ConfigError as exc:
            print(str(exc), file=sys.stderr)
            raise SystemExit(2) from exc
        print(f"{spec.name}: extract starts in Phase 1. Nothing was downloaded.")
        return
    parser.print_help()


if __name__ == "__main__":
    main()
