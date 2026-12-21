"""Data access repository for student records."""

import sqlite3

from src.models.entities import Student
from src.repositories.base_repository import BaseRepository
from src.utils.exceptions import RecordNotFoundError


class StudentRepository(BaseRepository):
    """Handles all parameterized SQL operations for the `students` table."""

    _ALLOWED_EXISTS_COLUMNS = frozenset({"roll_number", "email"})

    @staticmethod
    def _row_to_student(row: sqlite3.Row) -> Student:
        return Student(
            id=row["id"],
            roll_number=row["roll_number"],
            full_name=row["full_name"],
            email=row["email"],
            phone=row["phone"],
            department=row["department"],
            semester=row["semester"],
            gender=row["gender"],
            date_of_birth=row["date_of_birth"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
        )

    def create(self, student: Student) -> Student:
        """Insert a new student record and return it with generated ID and timestamps."""
        sql = """
            INSERT INTO students (
                roll_number, full_name, email, phone,
                department, semester, gender, date_of_birth
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?);
        """
        params = (
            student.roll_number,
            student.full_name,
            student.email,
            student.phone,
            student.department,
            student.semester,
            student.gender,
            student.date_of_birth,
        )
        with self._connection() as conn:
            try:
                cursor = conn.execute(sql, params)
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message="A student with this roll number or email already exists.",
                )
            row = conn.execute(
                "SELECT * FROM students WHERE id = ?;",
                (cursor.lastrowid,),
            ).fetchone()
        return self._row_to_student(row)

    def get_all(self) -> list[Student]:
        """Return all registered students ordered by roll number."""
        with self._connection() as conn:
            rows = conn.execute(
                "SELECT * FROM students ORDER BY roll_number ASC;"
            ).fetchall()
        return [self._row_to_student(row) for row in rows]

    def get_by_id(self, student_id: int) -> Student | None:
        """Retrieve a single student by primary key ID, or None if not found."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM students WHERE id = ?;",
                (student_id,),
            ).fetchone()
        return self._row_to_student(row) if row is not None else None

    def get_by_roll_number(self, roll_number: str) -> Student | None:
        """Retrieve a single student by unique roll number (case-insensitive)."""
        with self._connection() as conn:
            row = conn.execute(
                "SELECT * FROM students WHERE UPPER(roll_number) = UPPER(?);",
                (roll_number.strip(),),
            ).fetchone()
        return self._row_to_student(row) if row is not None else None

    def search(self, query: str) -> list[Student]:
        """Search students by full name, roll number, or email."""
        cleaned = query.strip()
        if not cleaned:
            return self.get_all()

        pattern = f"%{cleaned}%"
        sql = """
            SELECT * FROM students
            WHERE LOWER(full_name) LIKE LOWER(?)
               OR LOWER(roll_number) LIKE LOWER(?)
               OR LOWER(email) LIKE LOWER(?)
            ORDER BY roll_number ASC;
        """
        with self._connection() as conn:
            rows = conn.execute(sql, (pattern, pattern, pattern)).fetchall()
        return [self._row_to_student(row) for row in rows]

    def filter_by_department_and_semester(
        self,
        department: str | None = None,
        semester: int | None = None,
    ) -> list[Student]:
        """Filter students by optional department and/or semester."""
        clauses: list[str] = []
        params: list[object] = []

        if department is not None and department.strip():
            clauses.append("department = ?")
            params.append(department.strip())
        if semester is not None:
            clauses.append("semester = ?")
            params.append(semester)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        sql = f"SELECT * FROM students {where_sql} ORDER BY roll_number ASC;"
        with self._connection() as conn:
            rows = conn.execute(sql, tuple(params)).fetchall()
        return [self._row_to_student(row) for row in rows]

    def update(self, student: Student) -> Student:
        """Update an existing student's details by ID."""
        if student.id is None:
            raise RecordNotFoundError("Cannot update a student without a valid ID.")

        sql = """
            UPDATE students
            SET roll_number = ?,
                full_name = ?,
                email = ?,
                phone = ?,
                department = ?,
                semester = ?,
                gender = ?,
                date_of_birth = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = ?;
        """
        params = (
            student.roll_number,
            student.full_name,
            student.email,
            student.phone,
            student.department,
            student.semester,
            student.gender,
            student.date_of_birth,
            student.id,
        )
        with self._connection() as conn:
            try:
                cursor = conn.execute(sql, params)
            except sqlite3.IntegrityError as exc:
                self._raise_from_integrity_error(
                    exc,
                    duplicate_message="Another student already uses this roll number or email.",
                )
            if cursor.rowcount == 0:
                raise RecordNotFoundError(f"Student with ID {student.id} was not found.")
            row = conn.execute(
                "SELECT * FROM students WHERE id = ?;",
                (student.id,),
            ).fetchone()
        return self._row_to_student(row)

    def delete(self, student_id: int) -> bool:
        """Delete a student by ID (cascades to attendance and marks via foreign key)."""
        with self._connection() as conn:
            cursor = conn.execute(
                "DELETE FROM students WHERE id = ?;",
                (student_id,),
            )
            return cursor.rowcount > 0

    def roll_number_exists(
        self,
        roll_number: str,
        exclude_student_id: int | None = None,
    ) -> bool:
        """Return True if another student already has this roll number."""
        return self._value_exists("roll_number", roll_number.strip(), exclude_student_id)

    def email_exists(
        self,
        email: str,
        exclude_student_id: int | None = None,
    ) -> bool:
        """Return True if another student already has this email address."""
        return self._value_exists("email", email.strip(), exclude_student_id)

    def _value_exists(
        self,
        column: str,
        value: str,
        exclude_student_id: int | None = None,
    ) -> bool:
        if column not in self._ALLOWED_EXISTS_COLUMNS:
            raise ValueError(f"Unsupported uniqueness check column: {column}")

        sql = f"SELECT 1 FROM students WHERE LOWER({column}) = LOWER(?)"
        params: list[object] = [value]
        if exclude_student_id is not None:
            sql += " AND id != ?"
            params.append(exclude_student_id)
        sql += " LIMIT 1;"

        with self._connection() as conn:
            row = conn.execute(sql, tuple(params)).fetchone()
        return row is not None
