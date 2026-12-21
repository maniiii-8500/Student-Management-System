"""Data access repository for student attendance records."""

import sqlite3

from src.config import LATE_ATTENDANCE_WEIGHT
from src.models.entities import AttendanceRecord
from src.repositories.base_repository import BaseRepository
from src.utils.exceptions import RecordNotFoundError


class AttendanceRepository(BaseRepository):
    """Handles all parameterized SQL operations for the `attendance` table."""

    @staticmethod
    def _row_to_attendance(row: sqlite3.Row) -> AttendanceRecord:
        return AttendanceRecord(
            id=row["id"],
            student_id=row["student_id"],
            subject_id=row["subject_id"],
            attendance_date=row["attendance_date"],
            status=row["status"],
            remarks=row["remarks"],
        )

    def record_attendance(self, record: AttendanceRecord) -> AttendanceRecord:
        """Insert a single attendance entry; raises DuplicateRecordError on duplicate."""
        sql = """
            INSERT INTO attendance (student_id, subject_id, attendance_date, status, remarks)
            VALUES (?, ?, ?, ?, ?);
        """
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    sql,
                    (
                        record.student_id,
                        record.subject_id,
                        record.attendance_date,
                        record.status,
                        record.remarks,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message=(
                        f"Attendance already recorded for student {record.student_id}, "
                        f"subject {record.subject_id} on {record.attendance_date}."
                    ),
                    foreign_key_message="Referenced student or subject does not exist.",
                )
            row = conn.execute(
                "SELECT * FROM attendance WHERE id = ?;",
                (cursor.lastrowid,),
            ).fetchone()
        return self._row_to_attendance(row)

    def upsert_bulk_attendance(
        self,
        records: list[AttendanceRecord],
    ) -> list[AttendanceRecord]:
        """Insert or update multiple attendance entries atomically in one transaction."""
        if not records:
            return []

        upsert_sql = """
            INSERT INTO attendance (student_id, subject_id, attendance_date, status, remarks)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(student_id, subject_id, attendance_date)
            DO UPDATE SET
                status = excluded.status,
                remarks = excluded.remarks;
        """
        saved: list[AttendanceRecord] = []
        with self._connection() as conn:
            try:
                for record in records:
                    conn.execute(
                        upsert_sql,
                        (
                            record.student_id,
                            record.subject_id,
                            record.attendance_date,
                            record.status,
                            record.remarks,
                        ),
                    )
                    row = conn.execute(
                        """
                        SELECT * FROM attendance
                        WHERE student_id = ? AND subject_id = ? AND attendance_date = ?;
                        """,
                        (record.student_id, record.subject_id, record.attendance_date),
                    ).fetchone()
                    saved.append(self._row_to_attendance(row))
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message="Duplicate attendance record conflict.",
                    foreign_key_message="Referenced student or subject does not exist.",
                )
        return saved

    def get_by_student(
        self,
        student_id: int,
        subject_id: int | None = None,
    ) -> list[AttendanceRecord]:
        """Retrieve attendance records for a student, optionally filtered by subject."""
        sql = "SELECT * FROM attendance WHERE student_id = ?"
        params: list[object] = [student_id]
        if subject_id is not None:
            sql += " AND subject_id = ?"
            params.append(subject_id)
        sql += " ORDER BY attendance_date DESC, id DESC;"

        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_attendance(row) for row in rows]

    def get_by_subject(
        self,
        subject_id: int,
        attendance_date: str | None = None,
    ) -> list[AttendanceRecord]:
        """Retrieve attendance records for a subject, optionally for a single date."""
        sql = "SELECT * FROM attendance WHERE subject_id = ?"
        params: list[object] = [subject_id]
        if attendance_date is not None and attendance_date.strip():
            sql += " AND attendance_date = ?"
            params.append(attendance_date.strip())
        sql += " ORDER BY attendance_date DESC, student_id ASC;"

        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_attendance(row) for row in rows]

    def get_by_date_range(
        self,
        start_date: str,
        end_date: str,
        student_id: int | None = None,
        subject_id: int | None = None,
    ) -> list[AttendanceRecord]:
        """Retrieve attendance entries between `start_date` and `end_date` inclusive."""
        clauses = ["attendance_date BETWEEN ? AND ?"]
        params: list[object] = [start_date, end_date]
        if student_id is not None:
            clauses.append("student_id = ?")
            params.append(student_id)
        if subject_id is not None:
            clauses.append("subject_id = ?")
            params.append(subject_id)

        sql = (
            f"SELECT * FROM attendance WHERE {' AND '.join(clauses)} "
            "ORDER BY attendance_date DESC, student_id ASC;"
        )
        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_attendance(row) for row in rows]

    def update(self, record: AttendanceRecord) -> AttendanceRecord:
        """Update an existing attendance record by ID."""
        if record.id is None:
            raise RecordNotFoundError("Cannot update an attendance record without a valid ID.")

        sql = """
            UPDATE attendance
            SET student_id = ?,
                subject_id = ?,
                attendance_date = ?,
                status = ?,
                remarks = ?
            WHERE id = ?;
        """
        with self._connection() as conn:
            try:
                cursor = conn.execute(
                    sql,
                    (
                        record.student_id,
                        record.subject_id,
                        record.attendance_date,
                        record.status,
                        record.remarks,
                        record.id,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message="Another attendance record already exists for this student, subject, and date.",
                    foreign_key_message="Referenced student or subject does not exist.",
                )
            if cursor.rowcount == 0:
                raise RecordNotFoundError(f"Attendance record with ID {record.id} was not found.")
            row = conn.execute(
                "SELECT * FROM attendance WHERE id = ?;",
                (record.id,),
            ).fetchone()
        return self._row_to_attendance(row)

    def get_attendance_summary(
        self,
        student_id: int,
        subject_id: int | None = None,
        late_weight: float = LATE_ATTENDANCE_WEIGHT,
    ) -> dict[str, int | float]:
        """Compute attendance counts and percentage for a student (optionally per subject)."""
        sql = """
            SELECT
                COUNT(*) AS total_classes,
                COALESCE(SUM(CASE WHEN status = 'Present' THEN 1 ELSE 0 END), 0) AS present_count,
                COALESCE(SUM(CASE WHEN status = 'Absent' THEN 1 ELSE 0 END), 0) AS absent_count,
                COALESCE(SUM(CASE WHEN status = 'Late' THEN 1 ELSE 0 END), 0) AS late_count
            FROM attendance
            WHERE student_id = ?
        """
        params: list[object] = [student_id]
        if subject_id is not None:
            sql += " AND subject_id = ?"
            params.append(subject_id)
        sql += ";"

        with self._connection() as conn:
            row = conn.execute(sql, tuple(params)).fetchone()

        total = int(row["total_classes"]) if row is not None else 0
        present = int(row["present_count"]) if row is not None else 0
        absent = int(row["absent_count"]) if row is not None else 0
        late = int(row["late_count"]) if row is not None else 0

        if total == 0:
            percentage = 0.0
        else:
            effective_present = present + (late * late_weight)
            percentage = round((effective_present / total) * 100.0, 2)

        return {
            "total_classes": total,
            "present_count": present,
            "absent_count": absent,
            "late_count": late,
            "percentage": percentage,
        }

    def calculate_attendance_percentage(
        self,
        student_id: int,
        subject_id: int | None = None,
        late_weight: float = LATE_ATTENDANCE_WEIGHT,
    ) -> float:
        """Return only the computed attendance percentage (0.0 if no records exist)."""
        summary = self.get_attendance_summary(
            student_id=student_id,
            subject_id=subject_id,
            late_weight=late_weight,
        )
        return float(summary["percentage"])
