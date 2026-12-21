"""Application logging configuration using Python's standard logging module."""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from src.config import LOG_FILE_PATH


def setup_logger(
    name: str = "sms",
    log_file: Path = LOG_FILE_PATH,
    level: int = logging.INFO,
) -> logging.Logger:
    """Create and configure a reusable logger with rotating file and console output.

    Args:
        name: Logger namespace (use `"sms"` or module-prefixed names like `"sms.db"`).
        log_file: Destination path for persistent log files.
        level: Minimum severity level to capture.

    Returns:
        Configured `logging.Logger` instance.
    """
    logger = logging.getLogger(name)
    if logger.handlers:
        return logger

    logger.setLevel(level)
    logger.propagate = False

    log_file.parent.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        filename=log_file,
        maxBytes=1_048_576,  # 1 MB per file
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)

    console_handler = logging.StreamHandler()
    console_handler.setLevel(logging.WARNING)
    console_handler.setFormatter(formatter)

    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger
