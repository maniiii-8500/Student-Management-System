"""SQLite schema definition, indexes, and initial subject seed data.

Defines the normalized 4-table relational schema (`students`, `subjects`,
`attendance`, `marks`), enforces data integrity via CHECK, UNIQUE, and
FOREIGN KEY constraints, and seeds the default B.Tech AI & Data Science
subjects once on first launch.
"""

from pathlib import Path
import sqlite3

from src.config import DB_PATH, DEFAULT_SUBJECTS
from src.database.connection import get_connection
from src.utils.logger import setup_logger

logger = setup_logger("sms.schema")

CREATE_TABLES_SQL: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS students (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        roll_number TEXT NOT NULL UNIQUE,
        full_name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        phone TEXT NOT NULL,
        department TEXT NOT NULL,
        semester INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8),
        gender TEXT NOT NULL CHECK (gender IN ('Male', 'Female', 'Other')),
        date_of_birth TEXT NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS subjects (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        subject_code TEXT NOT NULL UNIQUE,
        subject_name TEXT NOT NULL,
        semester INTEGER NOT NULL CHECK (semester BETWEEN 1 AND 8),
        credits INTEGER NOT NULL CHECK (credits BETWEEN 1 AND 6)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        subject_id INTEGER NOT NULL,
        attendance_date TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('Present', 'Absent', 'Late')),
        remarks TEXT NOT NULL DEFAULT '',
        FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
        FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
        UNIQUE (student_id, subject_id, attendance_date)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS marks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        student_id INTEGER NOT NULL,
        subject_id INTEGER NOT NULL,
        exam_type TEXT NOT NULL CHECK (
            exam_type IN ('Internal 1', 'Internal 2', 'Lab', 'End Semester')
        ),
        marks_obtained REAL NOT NULL CHECK (marks_obtained >= 0),
        max_marks REAL NOT NULL CHECK (max_marks > 0 AND marks_obtained <= max_marks),
        recorded_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
        FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
        UNIQUE (student_id, subject_id, exam_type)
    );
    """,
)

CREATE_INDEXES_SQL: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS idx_students_name ON students(full_name);",
    "CREATE INDEX IF NOT EXISTS idx_students_dept_sem ON students(department, semester);",
    "CREATE INDEX IF NOT EXISTS idx_attendance_student_date ON attendance(student_id, attendance_date);",
    "CREATE INDEX IF NOT EXISTS idx_marks_student ON marks(student_id);",
)


def seed_subjects(conn: sqlite3.Connection) -> int:
    """Populate default B.Tech AI & Data Science subjects if none exist.

    Args:
        conn: Open SQLite connection inside an active transaction.

    Returns:
        Number of subjects inserted (0 if already populated).
    """
    row = conn.execute("SELECT COUNT(*) AS total FROM subjects;").fetchone()
    if row is not None and row["total"] > 0:
        return 0

    rows_to_insert = [
        (subject.subject_code, subject.subject_name, subject.semester, subject.credits)
        for subject in DEFAULT_SUBJECTS
    ]
    conn.executemany(
        """
        INSERT INTO subjects (subject_code, subject_name, semester, credits)
        VALUES (?, ?, ?, ?);
        """,
        rows_to_insert,
    )
    logger.info("Seeded %d default AI & Data Science subjects.", len(rows_to_insert))
    return len(rows_to_insert)


def initialize_schema_on_connection(conn: sqlite3.Connection) -> None:
    """Create tables, indexes, and initial seed data on an existing connection."""
    for statement in CREATE_TABLES_SQL:
        conn.execute(statement)

    for index_sql in CREATE_INDEXES_SQL:
        conn.execute(index_sql)

    seed_subjects(conn)


def initialize_database(db_path: Path | str = DB_PATH) -> None:
    """Initialize the SQLite database file, schema, indexes, and seed subjects."""
    with get_connection(db_path) as conn:
        initialize_schema_on_connection(conn)
    logger.info("Database initialized successfully at %s", db_path)
