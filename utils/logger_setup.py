"""
Logger setup for Telegram Bot AutoTrade.

Provides a factory function that returns a fully configured
:class:`logging.Logger` with both a rotating file handler and a
colour-capable console handler.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler
from typing import Optional

# ANSI escape codes for terminal colours
_COLORS = {
    "DEBUG": "\033[36m",       # cyan
    "INFO": "\033[32m",        # green
    "WARNING": "\033[33m",     # yellow
    "ERROR": "\033[31m",       # red
    "CRITICAL": "\033[41m",    # red background
    "RESET": "\033[0m",
}

_DEFAULT_FMT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
_DATE_FMT = "%Y-%m-%d %H:%M:%S"


class _ColourFormatter(logging.Formatter):
    """Logging formatter that prepends ANSI colour codes to the level name."""

    def format(self, record: logging.LogRecord) -> str:  # noqa: D102
        colour = _COLORS.get(record.levelname, "")
        reset = _COLORS["RESET"]
        record.levelname = f"{colour}{record.levelname}{reset}"
        return super().format(record)


def setup_logger(
    name: str,
    level: str = "INFO",
    log_file: Optional[str] = None,
    max_bytes: int = 10 * 1024 * 1024,
    backup_count: int = 5,
) -> logging.Logger:
    """
    Create and configure a named logger.

    Args:
        name: Logger name (typically the module name or application name).
        level: Logging level string, e.g. ``"DEBUG"``, ``"INFO"``.
        log_file: Path to the rotating log file.  When *None* only the
            console handler is attached.
        max_bytes: Maximum size of a single log file before rotation
            (default 10 MB).
        backup_count: Number of rotated backup files to keep.

    Returns:
        A fully configured :class:`logging.Logger`.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    logger = logging.getLogger(name)
    logger.setLevel(numeric_level)

    # Avoid adding duplicate handlers if the logger already exists
    if logger.handlers:
        return logger

    # ── Console handler ────────────────────────────────────────────────
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    use_colours = sys.stdout.isatty() or os.getenv("FORCE_COLOR", "").lower() in ("1", "true")
    if use_colours:
        console_handler.setFormatter(
            _ColourFormatter(fmt=_DEFAULT_FMT, datefmt=_DATE_FMT)
        )
    else:
        console_handler.setFormatter(
            logging.Formatter(fmt=_DEFAULT_FMT, datefmt=_DATE_FMT)
        )
    logger.addHandler(console_handler)

    # ── Rotating file handler ──────────────────────────────────────────
    if log_file:
        log_dir = os.path.dirname(log_file)
        if log_dir:
            os.makedirs(log_dir, exist_ok=True)
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=max_bytes,
            backupCount=backup_count,
            encoding="utf-8",
        )
        file_handler.setLevel(numeric_level)
        file_handler.setFormatter(
            logging.Formatter(fmt=_DEFAULT_FMT, datefmt=_DATE_FMT)
        )
        logger.addHandler(file_handler)

    logger.propagate = False
    return logger
