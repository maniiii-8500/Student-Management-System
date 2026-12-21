"""Domain entity dataclasses representing database records."""

from dataclasses import dataclass


@dataclass
class Student:
    """Represents a registered student profile."""

    roll_number: str
    full_name: str
    email: str
    phone: str
    department: str
    semester: int
    gender: str
    date_of_birth: str
    id: int | None = None
    created_at: str | None = None
    updated_at: str | None = None


@dataclass
class Subject:
    """Represents an academic course/subject."""

    subject_code: str
    subject_name: str
    semester: int
    credits: int = 4
    id: int | None = None


@dataclass
class AttendanceRecord:
    """Represents a single student attendance entry for a subject and date."""

    student_id: int
    subject_id: int
    attendance_date: str
    status: str = "Present"
    remarks: str = ""
    id: int | None = None


@dataclass
class MarkRecord:
    """Represents a student's exam score for a specific subject and exam type."""

    student_id: int
    subject_id: int
    exam_type: str
    marks_obtained: float
    max_marks: float = 100.0
    id: int | None = None
    recorded_at: str | None = None

    @property
    def percentage(self) -> float:
        """Compute percentage score for this mark entry."""
        if self.max_marks <= 0:
            return 0.0
        return round((self.marks_obtained / self.max_marks) * 100.0, 2)
