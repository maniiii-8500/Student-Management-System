"""Data access repository for academic subjects."""

import sqlite3

from src.models.entities import Subject
from src.repositories.base_repository import BaseRepository
from src.utils.exceptions import RecordNotFoundError, ValidationError


class SubjectRepository(BaseRepository):
    """Handles all parameterized SQL operations for the `subjects` table."""

    @staticmethod
    def _row_to_subject(row: sqlite3.Row) -> Subject:
        return Subject(
            id=row["id"],
            subject_code=row["subject_code"],
            subject_name=row["subject_name"],
            semester=row["semester"],
            credits=row["credits"],
        )

    def create(self, subject: Subject) -> Subject:
        """Insert a new subject and return it with its generated ID."""
        sql = """
            INSERT INTO subjects (subject_code, subject_name, semester, credits)
            VALUES (?, ?, ?, ?);
        """
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    sql,
                    (
                        subject.subject_code,
                        subject.subject_name,
                        subject.semester,
                        subject.credits,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message=f"Subject code '{subject.subject_code}' already exists.",
                )
            row = conn.execute(
                "SELECT * FROM subjects WHERE id = ?;",
                (cursor.lastrowid,),
            ).fetchone()
        return self._row_to_subject(row)

    def get_all(self) -> list[Subject]:
        """Return all subjects ordered by semester and subject code."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM subjects ORDER BY semester ASC, subject_code ASC;"
            ).fetchall()
        return [self._row_to_subject(row) for row in rows]

    def get_by_id(self, subject_id: int) -> Subject | None:
        """Retrieve a subject by primary key ID, or None if not found."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM subjects WHERE id = ?;",
                (subject_id,),
            ).fetchone()
        return self._row_to_subject(row) if row is not None else None

    def get_by_semester(self, semester: int) -> list[Subject]:
        """Return all subjects offered in a given semester."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM subjects WHERE semester = ? ORDER BY subject_code ASC;",
                (semester,),
            ).fetchall()
        return [self._row_to_subject(row) for row in rows]

    def update(self, subject: Subject) -> Subject:
        """Update an existing subject's details by ID."""
        if subject.id is None:
            raise RecordNotFoundError("Cannot update a subject without a valid ID.")

        sql = """
            UPDATE subjects
            SET subject_code = ?,
                subject_name = ?,
                semester = ?,
                credits = ?
            WHERE id = ?;
        """
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    sql,
                    (
                        subject.subject_code,
                        subject.subject_name,
                        subject.semester,
                        subject.credits,
                        subject.id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message=f"Another subject already uses code '{subject.subject_code}'.",
                )
            if cursor.rowcount == 0:
                raise RecordNotFoundError(f"Subject with ID {subject.id} was not found.")
            row = conn.execute(
                "SELECT * FROM subjects WHERE id = ?;",
                (subject.id,),
            ).fetchone()
        return self._row_to_subject(row)

    def delete(self, subject_id: int, force: bool = False) -> bool:
        """Delete a subject safely inside a transaction.

        Prevents accidental loss of linked attendance or marks unless `force=True`.
        """
        with self._connection() as conn:
            existing = conn.execute(
                "SELECT id FROM subjects WHERE id = ?;",
                (subject_id,),
            ).fetchone()
            if existing is None:
                return False

            if not force:
                att_count = conn.execute(
                    "SELECT COUNT(*) AS total FROM attendance WHERE subject_id = ?;",
                    (subject_id,),
                ).fetchone()["total"]
                marks_count = conn.execute(
                    "SELECT COUNT(*) AS total FROM marks WHERE subject_id = ?;",
                    (subject_id,),
                ).fetchone()["total"]
                if att_count > 0 or marks_count > 0:
                    raise ValidationError(
                        f"Cannot delete subject: {att_count} attendance and {marks_count} marks records exist."
                    )

            cursor = conn.execute(
                "DELETE FROM subjects WHERE id = ?;",
                (subject_id,),
            )
            return cursor.rowcount > 0
