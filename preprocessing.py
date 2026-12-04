"""Streaming Zstandard PGN preprocessing module for F20SC CW2 (Section 2.1)."""

import csv
import io
import os
import re
from typing import Dict, Iterator, Optional, TextIO

from errors import ChessAnalyticsError, DataFormatError, FileAccessError

PREPROCESSED_COLUMNS = [
    "white",
    "black",
    "white_pre_elo",
    "black_pre_elo",
    "white_post_elo",
    "black_post_elo",
    "game_rating",
    "opening",
    "time_control",
    "timestamp",
]

HEADER_RE = re.compile(r'^\[([A-Za-z0-9_]+)\s+"(.*)"\]$')


def _open_zst_text_stream(raw_path: str) -> TextIO:
    """Open a .zst compressed (or plain text) PGN file as a UTF-8 text stream."""
    if not os.path.isfile(raw_path):
        raise FileAccessError(f"Raw data file does not exist: {raw_path}")

    try:
        raw_fh = open(raw_path, "rb")
    except OSError as exc:
        raise FileAccessError(f"Cannot open raw data file '{raw_path}': {exc}") from exc

    # Check Zstandard magic bytes (0x28 0xB5 0x2F 0xFD)
    magic = raw_fh.read(4)
    raw_fh.seek(0)

    if magic != b"\x28\xb5\x2f\xfd":
        return io.TextIOWrapper(raw_fh, encoding="utf-8", errors="replace")

    # Python 3.14+ standard library compression.zstd
    try:
        from compression import zstd as std_zstd  # type: ignore

        dctx = std_zstd.ZstdDecompressor()
        binary_stream = dctx.stream_reader(raw_fh)
        return io.TextIOWrapper(binary_stream, encoding="utf-8", errors="replace")
    except ImportError:
        pass

    # Third-party zstandard package fallback
    try:
        import zstandard as zstd  # type: ignore

        dctx = zstd.ZstdDecompressor()
        binary_stream = dctx.stream_reader(raw_fh)
        return io.TextIOWrapper(binary_stream, encoding="utf-8", errors="replace")
    except ImportError as exc:
        raw_fh.close()
        raise ChessAnalyticsError(
            "Zstandard support is unavailable. Use Python 3.14+ (compression.zstd) or install 'zstandard'."
        ) from exc


def classify_time_control(tc_raw: str) -> Optional[str]:
    """Classify TimeControl ('initial+increment') into bullet, blitz, or rapid."""
    if not tc_raw or "+" not in tc_raw:
        return None
    parts = tc_raw.strip().split("+", 1)
    try:
        initial = int(parts[0])
        increment = int(parts[1])
    except ValueError:
        return None

    estimated_duration = initial + 40 * increment
    if 30 <= estimated_duration < 180:
        return "bullet"
    if 180 <= estimated_duration < 480:
        return "blitz"
    if 480 <= estimated_duration < 1500:
        return "rapid"
    return None


def extract_main_opening(opening_raw: str) -> str:
    """Strip variation after ':' from Opening header."""
    if not opening_raw:
        return ""
    return opening_raw.split(":", 1)[0].strip()


def _iter_pgn_headers(stream: TextIO) -> Iterator[Dict[str, str]]:
    """Stream PGN tag pairs game by game without loading the entire file into memory."""
    headers: Dict[str, str] = {}
    in_headers = False

    for line in stream:
        stripped = line.strip()
        if stripped.startswith("[") and stripped.endswith("]"):
            if not in_headers and headers:
                yield headers
                headers = {}
            in_headers = True
            match = HEADER_RE.match(stripped)
            if match:
                key, val = match.group(1), match.group(2).replace('\\"', '"').replace("\\\\", "\\")
                headers[key] = val
        else:
            if in_headers and stripped == "":
                in_headers = False

    if headers:
        yield headers


def _transform_game_headers(headers: Dict[str, str]) -> Optional[Dict[str, object]]:
    """Validate and transform one game's raw PGN headers into the target schema."""
    time_control = classify_time_control(headers.get("TimeControl", ""))
    if time_control is None:
        return None

    white = headers.get("White", "").strip()
    black = headers.get("Black", "").strip()
    opening = extract_main_opening(headers.get("Opening", ""))
    utc_date = headers.get("UTCDate", "").strip()
    utc_time = headers.get("UTCTime", "").strip()

    if not (white and black and opening and utc_date and utc_time):
        return None

    try:
        white_pre = int(headers["WhiteElo"])
        black_pre = int(headers["BlackElo"])
        white_diff = int(headers["WhiteRatingDiff"])
        black_diff = int(headers["BlackRatingDiff"])
    except (KeyError, ValueError):
        return None

    white_post = white_pre + white_diff
    black_post = black_pre + black_diff
    game_rating = (white_pre + black_pre) / 2.0
    timestamp = f"{utc_date} {utc_time}"

    return {
        "white": white,
        "black": black,
        "white_pre_elo": white_pre,
        "black_pre_elo": black_pre,
        "white_post_elo": white_post,
        "black_post_elo": black_post,
        "game_rating": f"{game_rating:.1f}" if not game_rating.is_integer() else str(int(game_rating)),
        "opening": opening,
        "time_control": time_control,
        "timestamp": timestamp,
    }


def preprocess_pgn_file(raw_path: str, out_path: str) -> int:
    """Preprocess a Lichess PGN (.zst or plain) file into a clean CSV dataset.

    Returns the number of kept games.
    """
    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir and not os.path.isdir(out_dir):
        raise FileAccessError(f"Output directory does not exist: {out_dir}")

    stream = _open_zst_text_stream(raw_path)
    kept_count = 0
    saw_any_headers = False

    try:
        with stream, open(out_path, "w", encoding="utf-8", newline="") as out_fh:
            writer = csv.DictWriter(out_fh, fieldnames=PREPROCESSED_COLUMNS)
            writer.writeheader()

            for headers in _iter_pgn_headers(stream):
                saw_any_headers = True
                row = _transform_game_headers(headers)
                if row is not None:
                    writer.writerow(row)
                    kept_count += 1
    except ChessAnalyticsError:
        raise
    except OSError as exc:
        raise FileAccessError(f"Failed while writing preprocessed data to '{out_path}': {exc}") from exc
    except Exception as exc:
        raise DataFormatError(f"Malformed compressed/PGN input in '{raw_path}': {exc}") from exc

    if not saw_any_headers:
        raise DataFormatError(f"No valid PGN game headers found in '{raw_path}'.")

    return kept_count
