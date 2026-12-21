"""Data access repository for student academic marks."""

import sqlite3

from src.models.entities import MarkRecord
from src.repositories.base_repository import BaseRepository
from src.utils.exceptions import RecordNotFoundError


class MarksRepository(BaseRepository):
    """Handles all parameterized SQL operations for the `marks` table."""

    @staticmethod
    def _row_to_mark(row: sqlite3.Row) -> MarkRecord:
        return MarkRecord(
            id=row["id"],
            student_id=row["student_id"],
            subject_id=row["subject_id"],
            exam_type=row["exam_type"],
            marks_obtained=float(row["marks_obtained"]),
            max_marks=float(row["max_marks"]),
            recorded_at=row["recorded_at"],
        )

    def record_marks(self, record: MarkRecord) -> MarkRecord:
        """Insert a new exam mark entry; raises DuplicateRecordError on duplicate."""
        sql = """
            INSERT INTO marks (student_id, subject_id, exam_type, marks_obtained, max_marks)
            VALUES (?, ?, ?, ?, ?);
        """
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    sql,
                    (
                        record.student_id,
                        record.subject_id,
                        record.exam_type,
                        record.marks_obtained,
                        record.max_marks,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message=(
                        f"Marks already recorded for student {record.student_id}, "
                        f"subject {record.subject_id}, exam '{record.exam_type}'."
                    ),
                    foreign_key_message="Referenced student or subject does not exist.",
                )
            row = conn.execute(
                "SELECT * FROM marks WHERE id = ?;",
                (cursor.lastrowid,),
            ).fetchone()
        return self._row_to_mark(row)

    def get_by_student(
        self,
        student_id: int,
        subject_id: int | None = None,
    ) -> list[MarkRecord]:
        """Retrieve all marks for a student, optionally filtered by subject."""
        sql = "SELECT * FROM marks WHERE student_id = ?"
        params: list[object] = [student_id]
        if subject_id is not None:
            sql += " AND subject_id = ?"
            params.append(subject_id)
        sql += " ORDER BY subject_id ASC, exam_type ASC;"

        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_mark(row) for row in rows]

    def get_by_subject(
        self,
        subject_id: int,
        exam_type: str | None = None,
    ) -> list[MarkRecord]:
        """Retrieve all marks for a subject, optionally filtered by exam type."""
        sql = "SELECT * FROM marks WHERE subject_id = ?"
        params: list[object] = [subject_id]
        if exam_type is not None and exam_type.strip():
            sql += " AND exam_type = ?"
            params.append(exam_type.strip())
        sql += " ORDER BY student_id ASC, exam_type ASC;"

        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_mark(row) for row in rows]

    def update(self, record: MarkRecord) -> MarkRecord:
        """Update an existing mark record by ID."""
        if record.id is None:
            raise RecordNotFoundError("Cannot update marks without a valid ID.")

        sql = """
            UPDATE marks
            SET student_id = ?,
                subject_id = ?,
                exam_type = ?,
                marks_obtained = ?,
                max_marks = ?,
                recorded_at = CURRENT_TIMESTAMP
            WHERE id = ?;
        """
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    sql,
                    (
                        record.student_id,
                        record.subject_id,
                        record.exam_type,
                        record.marks_obtained,
                        record.max_marks,
                        record.id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message="Another mark entry already exists for this student, subject, and exam type.",
                    foreign_key_message="Referenced student or subject does not exist.",
                )
            if cursor.rowcount == 0:
                raise RecordNotFoundError(f"Mark record with ID {record.id} was not found.")
            row = conn.execute(
                "SELECT * FROM marks WHERE id = ?;",
                (record.id,),
            ).fetchone()
        return self._row_to_mark(row)

    def delete(self, mark_id: int) -> bool:
        """Delete a mark entry by ID."""
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM marks WHERE id = ?;",
                (mark_id,),
            )
            return cursor.rowcount > 0

    def get_subject_wise_percentages(self, student_id: int) -> list[dict[str, object]]:
        """Aggregate marks and compute percentage per subject for a given student."""
        sql = """
            SELECT
                s.id AS subject_id,
                s.subject_code,
                s.subject_name,
                s.semester,
                s.credits,
                COUNT(m.id) AS exam_count,
                COALESCE(SUM(m.marks_obtained), 0.0) AS total_obtained,
                COALESCE(SUM(m.max_marks), 0.0) AS total_max
            FROM marks m
            INNER JOIN subjects s ON s.id = m.subject_id
            WHERE m.student_id = ?
            GROUP BY s.id, s.subject_code, s.subject_name, s.semester, s.credits
            ORDER BY s.semester ASC, s.subject_code ASC;
        """
        with self._connection() as conn:
            rows = conn.execute(sql, (student_id,)).fetchall()

        results: list[dict[str, object]] = []
        for row in rows:
            total_obtained = float(row["total_obtained"])
            total_max = float(row["total_max"])
            percentage = round((total_obtained / total_max) * 100.0, 2) if total_max > 0 else 0.0
            results.append(
                {
                    "subject_id": int(row["subject_id"]),
                    "subject_code": row["subject_code"],
                    "subject_name": row["subject_name"],
                    "semester": int(row["semester"]),
                    "credits": int(row["credits"]),
                    "exam_count": int(row["exam_count"]),
                    "total_obtained": round(total_obtained, 2),
                    "total_max": round(total_max, 2),
                    "percentage": percentage,
                }
            )
        return results
