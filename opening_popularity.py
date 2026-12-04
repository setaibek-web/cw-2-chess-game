"""Opening popularity analysis and visualization module for F20SC CW2 (Section 2.2)."""

import csv
import os
from collections import Counter
from typing import Dict, List, Optional, Tuple

from errors import ChessAnalyticsError, DataFormatError, FileAccessError, InvalidInputError
from preprocessing import PREPROCESSED_COLUMNS

VALID_TIME_CONTROLS = {"bullet", "blitz", "rapid"}


def compute_opening_popularity(
    datafile: str,
    time_control: Optional[str] = None,
    min_rating: Optional[int] = None,
    max_rating: Optional[int] = None,
) -> Tuple[List[Tuple[str, float]], int]:
    """Calculate openings appearing in >= 1% of filtered games.

    Returns:
        (sorted_openings, total_matching_games)
        where sorted_openings is a list of (opening_name, percentage) sorted descending.
    """
    if time_control is not None and time_control not in VALID_TIME_CONTROLS:
        raise InvalidInputError(
            f"Invalid time control '{time_control}'. Must be one of: bullet, blitz, rapid."
        )

    if min_rating is not None and max_rating is not None and min_rating > max_rating:
        raise InvalidInputError(
            f"min-rating ({min_rating}) cannot be greater than max-rating ({max_rating})."
        )

    if not os.path.isfile(datafile):
        raise FileAccessError(f"Preprocessed data file does not exist: {datafile}")

    opening_counts: Counter = Counter()
    total_games = 0

    try:
        with open(datafile, "r", encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            if reader.fieldnames is None or not set(PREPROCESSED_COLUMNS).issubset(set(reader.fieldnames)):
                raise DataFormatError(
                    f"Data file '{datafile}' is missing required preprocessed columns."
                )

            for line_num, row in enumerate(reader, start=2):
                tc = row["time_control"].strip()
                if tc not in VALID_TIME_CONTROLS:
                    raise DataFormatError(f"Invalid time_control '{tc}' at row {line_num}.")

                if time_control is not None and tc != time_control:
                    continue

                try:
                    rating = float(row["game_rating"])
                except ValueError as exc:
                    raise DataFormatError(
                        f"Invalid game_rating '{row['game_rating']}' at row {line_num}."
                    ) from exc

                if min_rating is not None and rating < min_rating:
                    continue
                if max_rating is not None and rating > max_rating:
                    continue

                opening = row["opening"].strip()
                if not opening:
                    raise DataFormatError(f"Empty opening name at row {line_num}.")

                opening_counts[opening] += 1
                total_games += 1

    except ChessAnalyticsError:
        raise
    except OSError as exc:
        raise FileAccessError(f"Cannot read data file '{datafile}': {exc}") from exc

    if total_games == 0:
        return [], 0

    popular: List[Tuple[str, float]] = []
    for opening, count in opening_counts.items():
        pct = (count / total_games) * 100.0
        if pct >= 1.0:
            popular.append((opening, pct))

    popular.sort(key=lambda item: (-item[1], item[0]))
    return popular, total_games


def plot_opening_popularity(
    popular_openings: List[Tuple[str, float]],
    time_control: Optional[str] = None,
    min_rating: Optional[int] = None,
    max_rating: Optional[int] = None,
    show: bool = True,
):
    """Display a bar chart of popular openings (>= 1% share) using matplotlib."""
    try:
        import matplotlib.pyplot as plt
    except ImportError as exc:
        raise ChessAnalyticsError(
            "matplotlib is required to plot opening popularity. Install it with 'pip install matplotlib'."
        ) from exc

    if not popular_openings:
        raise InvalidInputError("No openings reached the >= 1% threshold for the selected filters.")

    names = [item[0] for item in popular_openings]
    percentages = [item[1] for item in popular_openings]

    fig, ax = plt.subplots(figsize=(max(9, len(names) * 0.65), 6))
    bars = ax.bar(names, percentages, color="#2b5c8f", edgecolor="#1a3958")

    tc_label = time_control if time_control else "all time controls"
    low_label = str(min_rating) if min_rating is not None else "-inf"
    high_label = str(max_rating) if max_rating is not None else "+inf"
    ax.set_title(f"Popular Openings (>= 1%) | {tc_label} | rating [{low_label}, {high_label}]")
    ax.set_xlabel("Opening")
    ax.set_ylabel("Percentage of Games (%)")
    ax.set_ylim(0, max(percentages) * 1.15)

    plt.xticks(rotation=45, ha="right")
    for bar, pct in zip(bars, percentages):
        ax.text(
            bar.get_x() + bar.get_width() / 2.0,
            bar.get_height() + max(percentages) * 0.015,
            f"{pct:.2f}%",
            ha="center",
            va="bottom",
            fontsize=8,
        )

    plt.tight_layout()
    if show:
        plt.show()
    return fig
