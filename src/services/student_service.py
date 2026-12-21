"""Business logic service for student registration, search, update, and deletion."""

from pathlib import Path

from src.config import DB_PATH
from src.models.entities import Student
from src.repositories.student_repository import StudentRepository
from src.utils.exceptions import DuplicateRecordError, RecordNotFoundError
from src.utils.validators import (
    validate_date_of_birth,
    validate_department,
    validate_email,
    validate_full_name,
    validate_gender,
    validate_phone,
    validate_roll_number,
    validate_semester,
)


class StudentService:
    """Coordinates validation, uniqueness checks, and repository operations for students."""

    def __init__(
        self,
        db_path: Path | str = DB_PATH,
        student_repo: StudentRepository | None = None,
    ) -> None:
        self.student_repo = student_repo or StudentRepository(db_path)

    @staticmethod
    def _build_validated_student(
        roll_number: str,
        full_name: str,
        email: str,
        phone: str,
        department: str,
        semester: int | str,
        gender: str,
        date_of_birth: str,
        student_id: int | None = None,
    ) -> Student:
        """Validate and normalize all student fields into a Student dataclass."""
        return Student(
            id=student_id,
            roll_number=validate_roll_number(roll_number),
            full_name=validate_full_name(full_name),
            email=validate_email(email),
            phone=validate_phone(phone),
            department=validate_department(department),
            semester=validate_semester(semester),
            gender=validate_gender(gender),
            date_of_birth=validate_date_of_birth(date_of_birth),
        )

    def _ensure_unique_identifiers(
        self,
        roll_number: str,
        email: str,
        exclude_student_id: int | None = None,
    ) -> None:
        """Ensure roll number and email are not already used by another student."""
        if self.student_repo.roll_number_exists(roll_number, exclude_student_id):
            raise DuplicateRecordError(
                f"A student with roll number '{roll_number}' is already registered."
            )
        if self.student_repo.email_exists(email, exclude_student_id):
            raise DuplicateRecordError(
                f"A student with email '{email}' is already registered."
            )

    def register_student(
        self,
        roll_number: str,
        full_name: str,
        email: str,
        phone: str,
        department: str,
        semester: int | str,
        gender: str,
        date_of_birth: str,
    ) -> Student:
        """Validate inputs and register a new student."""
        student = self._build_validated_student(
            roll_number=roll_number,
            full_name=full_name,
            email=email,
            phone=phone,
            department=department,
            semester=semester,
            gender=gender,
            date_of_birth=date_of_birth,
        )
        self._ensure_unique_identifiers(student.roll_number, student.email)
        return self.student_repo.create(student)

    def update_student(
        self,
        student_id: int,
        roll_number: str,
        full_name: str,
        email: str,
        phone: str,
        department: str,
        semester: int | str,
        gender: str,
        date_of_birth: str,
    ) -> Student:
        """Validate inputs and update an existing student's details."""
        existing = self.get_student_by_id(student_id)
        updated_student = self._build_validated_student(
            roll_number=roll_number,
            full_name=full_name,
            email=email,
            phone=phone,
            department=department,
            semester=semester,
            gender=gender,
            date_of_birth=date_of_birth,
            student_id=existing.id,
        )
        self._ensure_unique_identifiers(
            updated_student.roll_number,
            updated_student.email,
            exclude_student_id=existing.id,
        )
        return self.student_repo.update(updated_student)

    def delete_student(self, student_id: int) -> bool:
        """Delete a student record by ID after verifying it exists."""
        self.get_student_by_id(student_id)
        return self.student_repo.delete(student_id)

    def get_student_by_id(self, student_id: int) -> Student:
        """Return a student by ID or raise RecordNotFoundError."""
        student = self.student_repo.get_by_id(student_id)
        if student is None:
            raise RecordNotFoundError(f"Student with ID {student_id} was not found.")
        return student

    def get_all_students(self) -> list[Student]:
        """Return all registered students."""
        return self.student_repo.get_all()

    def search_students(self, query: str) -> list[Student]:
        """Search students by name, roll number, or email."""
        return self.student_repo.search(query)

    def filter_students(
        self,
        department: str | None = None,
        semester: int | str | None = None,
    ) -> list[Student]:
        """Filter students by validated optional department and/or semester."""
        validated_dept = (
            validate_department(department)
            if department is not None and department.strip()
            else None
        )
        validated_sem = (
            validate_semester(semester)
            if semester is not None and str(semester).strip() != ""
            else None
        )
        return self.student_repo.filter_by_department_and_semester(
            department=validated_dept,
            semester=validated_sem,
        )

    def search_and_filter_students(
        self,
        query: str = "",
        department: str | None = None,
        semester: int | str | None = None,
    ) -> list[Student]:
        """Combine keyword search with optional department and semester filters."""
        filtered = self.filter_students(department=department, semester=semester)
        cleaned_query = query.strip().lower()
        if not cleaned_query:
            return filtered

        return [
            student
            for student in filtered
            if cleaned_query in student.full_name.lower()
            or cleaned_query in student.roll_number.lower()
            or cleaned_query in student.email.lower()
        ]
