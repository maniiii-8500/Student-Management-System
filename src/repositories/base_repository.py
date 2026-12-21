"""Shared base class for SQLite repositories.

Centralizes database path configuration, connection access, and translation
of SQLite integrity constraint errors into domain-specific exceptions.
"""

from pathlib import Path
import sqlite3
from typing import NoReturn

from src.config import DB_PATH
from src.database.connection import get_connection
from src.utils.exceptions import DatabaseError, DuplicateRecordError, RecordNotFoundError


class BaseRepository:
    """Common foundation for all data access repository classes."""

    def __init__(self, db_path: Path | str = DB_PATH) -> None:
        self.db_path = db_path

    def _connection(self):
        """Return a transaction-managed SQLite connection context manager."""
        return get_connection(self.db_path)

    @staticmethod
    def _raise_from_integrity_error(
        exc: sqlite3.IntegrityError,
        duplicate_message: str,
        foreign_key_message: str = "Referenced record does not exist.",
    ) -> NoReturn:
        """Translate SQLite IntegrityError codes into clean domain exceptions."""
        error_text = str(exc).upper()
        if "UNIQUE" in error_text:
            raise DuplicateRecordError(duplicate_message) from exc
        if "FOREIGN KEY" in error_text:
            raise RecordNotFoundError(foreign_key_message) from exc
        raise DatabaseError(f"Database constraint violation: {exc}") from exc
