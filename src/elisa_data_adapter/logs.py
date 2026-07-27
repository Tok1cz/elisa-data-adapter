"""Per-run execution logging for the GUI adapter.

The installed exe lives under ``C:\\Program Files`` and runs as a normal user,
so it cannot write next to itself. Logs therefore go to a rotating file under
``%LOCALAPPDATA%\\ELISA Data Adapter\\logs`` (falling back to the temp dir),
which is always writable and survives between runs. Every run appends its PDF
path, one line per report, and any crash traceback, so a broken run can be
diagnosed after the fact.
"""
import logging
import os
import tempfile
from logging.handlers import RotatingFileHandler
from typing import Optional

APP_DIR_NAME = "ELISA Data Adapter"
LOG_FILE_NAME = "elisa-data-adapter.log"
LOGGER_NAME = "elisa_data_adapter"

_MAX_BYTES = 1_000_000
_BACKUP_COUNT = 3


def log_directory() -> str:
    """The directory the log file lives in, creating it if needed."""
    base = os.environ.get("LOCALAPPDATA") or tempfile.gettempdir()
    directory = os.path.join(base, APP_DIR_NAME, "logs")
    os.makedirs(directory, exist_ok=True)
    return directory


def log_path() -> str:
    """Full path of the rotating log file."""
    return os.path.join(log_directory(), LOG_FILE_NAME)


def configure_logging() -> str:
    """Attach a rotating file handler to the package logger once.

    Returns the log file path so callers can show it in the UI. Safe to call
    more than once; the handler is only added on the first call.
    """
    logger = logging.getLogger(LOGGER_NAME)
    logger.setLevel(logging.INFO)

    path = log_path()
    if not any(isinstance(h, RotatingFileHandler) for h in logger.handlers):
        handler = RotatingFileHandler(
            path, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT, encoding="utf-8"
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(message)s")
        )
        logger.addHandler(handler)
    return path


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """The package logger, or a child of it."""
    if name:
        return logging.getLogger("{}.{}".format(LOGGER_NAME, name))
    return logging.getLogger(LOGGER_NAME)
