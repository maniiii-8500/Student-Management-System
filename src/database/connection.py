"""SQLite database connection and transaction management.

All database interactions flow through this module so that foreign key
enforcement, Row mapping, directory creation, and transaction commit/rollback
behavior are applied consistently across the entire application.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sqlite3

from src.config import DB_PATH
from src.utils.exceptions import DatabaseError
from src.utils.logger import setup_logger

logger = setup_logger("sms.database")


def create_connection(db_path: Path | str = DB_PATH) -> sqlite3.Connection:
    """Open a configured SQLite connection with foreign keys enabled.

    Args:
        db_path: Filesystem path to the SQLite database file, or `":memory:"`.

    Returns:
        An open `sqlite3.Connection` configured with `sqlite3.Row` and
        `PRAGMA foreign_keys = ON`.
    """
    target = str(db_path)
    if target != ":memory:":
        Path(target).parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(target, timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def get_connection(db_path: Path | str = DB_PATH) -> Iterator[sqlite3.Connection]:
    """Yield a transaction-managed SQLite connection and close it on exit.

    Automatically commits when the `with` block completes cleanly, rolls back
    on any exception, wraps unexpected `sqlite3.Error` exceptions into
    `DatabaseError`, and guarantees the connection is closed.
    """
    conn: sqlite3.Connection | None = None
    try:
        conn = create_connection(db_path)
        yield conn
        conn.commit()
    except sqlite3.Error as exc:
        if conn is not None:
            conn.rollback()
        logger.exception("SQLite error during transaction: %s", exc)
        raise DatabaseError(f"Database operation failed: {exc}") from exc
    except Exception:
        if conn is not None:
            conn.rollback()
        raise
    finally:
        if conn is not None:
            conn.close()
