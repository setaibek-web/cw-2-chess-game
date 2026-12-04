"""Custom exceptions for F20SC CW2 Chess Data Analytics application."""


class ChessAnalyticsError(Exception):
    """Base exception for all application-specific errors."""


class FileAccessError(ChessAnalyticsError):
    """Raised when an input or output file cannot be read, found, or written."""


class DataFormatError(ChessAnalyticsError):
    """Raised when input PGN/ZST or preprocessed data has invalid formatting or missing columns."""


class InvalidInputError(ChessAnalyticsError):
    """Raised when user arguments or parameter values (time control, ratings, player, etc.) are invalid."""
