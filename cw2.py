#!/usr/bin/env python3
"""Main CLI & GUI entry point for F20SC CW2: Data Analytics of Chess Games."""

import argparse
import sys
from typing import List, Optional

from errors import ChessAnalyticsError, InvalidInputError
from opening_popularity import VALID_TIME_CONTROLS, compute_opening_popularity, plot_opening_popularity
from preprocessing import preprocess_pgn_file


class CLIArgumentParser(argparse.ArgumentParser):
    """Custom ArgumentParser that raises InvalidInputError instead of calling sys.exit directly."""

    def error(self, message: str) -> None:
        raise InvalidInputError(f"Invalid command line arguments: {message}")


def build_parser() -> CLIArgumentParser:
    parser = CLIArgumentParser(
        prog="cw2.py",
        description="F20SC CW2: Data Analytics of Chess Games",
        add_help=True,
    )

    # File arguments
    parser.add_argument("--raw-data-in", dest="raw_data_in", help="Path to raw Lichess .zst PGN file")
    parser.add_argument("--outfile", dest="outfile", help="Path to output preprocessed file")
    parser.add_argument("--datafile", dest="datafile", help="Path to preprocessed data file")

    # Task flags
    parser.add_argument(
        "--popular-openings",
        action="store_true",
        help="Display bar chart of popular openings (>= 1%%)",
    )
    parser.add_argument(
        "--top10",
        action="store_true",
        help="Display top 10 most improved players",
    )
    parser.add_argument(
        "--players-similar-to",
        dest="players_similar_to",
        help="Target player username for similarity analysis",
    )

    # Filter & metric options
    parser.add_argument(
        "--time-control",
        dest="time_control",
        help="Time control filter: bullet, blitz, or rapid",
    )
    parser.add_argument("--min-rating", dest="min_rating", type=int, help="Minimum game rating (integer)")
    parser.add_argument("--max-rating", dest="max_rating", type=int, help="Maximum game rating (integer)")
    parser.add_argument(
        "--time-formats",
        action="store_true",
        help="Use time-format distribution similarity metric",
    )
    parser.add_argument(
        "--black-openings",
        action="store_true",
        help="Use favourite opening as black similarity metric",
    )

    return parser


def _validate_time_control(tc: Optional[str], required: bool = False) -> Optional[str]:
    if tc is None:
        if required:
            raise InvalidInputError("--time-control is required (bullet, blitz, or rapid).")
        return None
    if tc not in VALID_TIME_CONTROLS:
        raise InvalidInputError(f"Unknown time control '{tc}'. Expected one of: bullet, blitz, rapid.")
    return tc


def run_cli(argv: List[str]) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    modes = [
        bool(args.raw_data_in or args.outfile),
        bool(args.popular_openings),
        bool(args.top10),
        bool(args.players_similar_to is not None),
    ]
    if sum(modes) == 0:
        raise InvalidInputError("No task specified. Use --help to see available options.")
    if sum(modes) > 1:
        raise InvalidInputError("Please specify only one analysis/preprocessing task at a time.")

    # Task 2.1: Data preprocessing (Member 1)
    if args.raw_data_in or args.outfile:
        if not args.raw_data_in or not args.outfile:
            raise InvalidInputError("Both --raw-data-in and --outfile must be provided together.")
        kept = preprocess_pgn_file(args.raw_data_in, args.outfile)
        print(f"Preprocessing complete. Saved {kept} games to '{args.outfile}'.")
        return 0

    # Task 2.2: Opening popularity (Member 1)
    if args.popular_openings:
        if not args.datafile:
            raise InvalidInputError("--datafile is required for --popular-openings.")
        tc = _validate_time_control(args.time_control, required=False)
        popular, total = compute_opening_popularity(
            datafile=args.datafile,
            time_control=tc,
            min_rating=args.min_rating,
            max_rating=args.max_rating,
        )
        if total == 0:
            raise InvalidInputError("No games matched the specified filters.")
        print(f"Analysed {total} games. Openings with >= 1% share:")
        for name, pct in popular:
            print(f"  {name}: {pct:.2f}%")
        plot_opening_popularity(
            popular_openings=popular,
            time_control=tc,
            min_rating=args.min_rating,
            max_rating=args.max_rating,
            show=True,
        )
        return 0

    # Task 2.3: Most improved players (Hook for Member 2)
    if args.top10:
        if not args.datafile:
            raise InvalidInputError("--datafile is required for --top10.")
        tc = _validate_time_control(args.time_control, required=True)
        try:
            from player_analytics import get_most_improved_players  # type: ignore
        except ImportError as exc:
            raise ChessAnalyticsError("Module 'player_analytics.py' (Member 2) is not integrated yet.") from exc

        results = get_most_improved_players(args.datafile, tc)
        for rank, row in enumerate(results, start=1):
            print(f"{rank}. {row}")
        return 0

    # Task 2.4: Player similarity (Hook for Member 2)
    if args.players_similar_to is not None:
        if not args.datafile:
            raise InvalidInputError("--datafile is required for --players-similar-to.")
        if args.time_formats == args.black_openings:
            raise InvalidInputError("Specify exactly one of --time-formats or --black-openings.")
        metric_name = "time_formats" if args.time_formats else "black_openings"
        try:
            from player_analytics import get_similar_players  # type: ignore
        except ImportError as exc:
            raise ChessAnalyticsError("Module 'player_analytics.py' (Member 2) is not integrated yet.") from exc

        results = get_similar_players(args.datafile, args.players_similar_to, metric_name)
        for rank, row in enumerate(results, start=1):
            print(f"{rank}. {row}")
        return 0

    return 0


def launch_gui() -> int:
    """Launch GUI when cw2.py is invoked with no command line arguments (Hook for Member 3)."""
    try:
        from gui import run_gui  # type: ignore
    except ImportError:
        print(
            "Error: GUI module ('gui.py', Member 3) is not integrated yet. "
            "Run with CLI arguments (e.g., 'python cw2.py --help').",
            file=sys.stderr,
        )
        return 1
    run_gui()
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    if len(args) == 0:
        return launch_gui()

    try:
        return run_cli(args)
    except ChessAnalyticsError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Exception as exc:
        print(f"Unexpected error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
