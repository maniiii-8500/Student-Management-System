"""Reusable input validation helpers for the Student Management System.

All validators raise `ValidationError` with clear, user-friendly messages and
the offending field name so the UI can report helpful feedback without mixing
validation rules into Tkinter forms or SQL repositories.
"""

from datetime import date
import math
import re

from src.config import (
    ATTENDANCE_STATUSES,
    DEPARTMENTS,
    EXAM_TYPES,
    GENDERS,
    SEMESTERS,
)
from src.utils.exceptions import ValidationError

_ROLL_NUMBER_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{2,19}$")
_NAME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z .'-]{1,99}$")
_EMAIL_PATTERN = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_PATTERN = re.compile(r"^\+?\d{10,15}$")
_SUBJECT_CODE_PATTERN = re.compile(r"^[A-Z0-9][A-Z0-9_-]{1,14}$")


def validate_non_empty(value: str | None, field_label: str, field_name: str) -> str:
    """Ensure a string value is provided and non-blank after trimming."""
    if not isinstance(value, str) or not value.strip():
        raise ValidationError(f"{field_label} is required.", field=field_name)
    return value.strip()


def _validate_choice(
    value: str | None,
    allowed_values: tuple[str, ...],
    field_label: str,
    field_name: str,
) -> str:
    """Validate that a string matches one of the allowed options (case-insensitive)."""
    cleaned = validate_non_empty(value, field_label, field_name)
    lookup = {option.lower(): option for option in allowed_values}
    matched = lookup.get(cleaned.lower())
    if matched is None:
        options_text = ", ".join(allowed_values)
        raise ValidationError(
            f"{field_label} must be one of: {options_text}.",
            field=field_name,
        )
    return matched


def validate_full_name(full_name: str | None) -> str:
    """Validate and normalize a student's full name."""
    cleaned = " ".join(validate_non_empty(full_name, "Full name", "full_name").split())
    if not _NAME_PATTERN.fullmatch(cleaned):
        raise ValidationError(
            "Full name must be 2-100 characters and contain only letters, spaces, dots, hyphens, or apostrophes.",
            field="full_name",
        )
    return cleaned


def validate_roll_number(roll_number: str | None) -> str:
    """Validate and normalize a student's roll number (uppercased)."""
    cleaned = validate_non_empty(roll_number, "Roll number", "roll_number").upper()
    if not _ROLL_NUMBER_PATTERN.fullmatch(cleaned):
        raise ValidationError(
            "Roll number must be 3-20 characters (letters, digits, '-' or '_').",
            field="roll_number",
        )
    return cleaned


def validate_email(email: str | None) -> str:
    """Validate and normalize an email address (lowercased)."""
    cleaned = validate_non_empty(email, "Email address", "email").lower()
    if len(cleaned) > 150 or not _EMAIL_PATTERN.fullmatch(cleaned):
        raise ValidationError(
            "Please enter a valid email address (e.g., student@college.edu).",
            field="email",
        )
    return cleaned


def validate_phone(phone: str | None) -> str:
    """Validate and normalize a phone number (allows spaces or hyphens in input)."""
    raw = validate_non_empty(phone, "Phone number", "phone")
    normalized = raw.replace(" ", "").replace("-", "")
    if not _PHONE_PATTERN.fullmatch(normalized):
        raise ValidationError(
            "Phone number must contain 10 to 15 digits (optional leading '+').",
            field="phone",
        )
    return normalized


def validate_department(department: str | None) -> str:
    """Validate that the department is one of the configured academic departments."""
    return _validate_choice(department, DEPARTMENTS, "Department", "department")


def validate_semester(semester: int | str | None) -> int:
    """Validate that semester is an integer between 1 and 8 inclusive."""
    return _parse_int_in_range(
        semester,
        min(SEMESTERS),
        max(SEMESTERS),
        "Semester",
        "semester",
    )


def validate_gender(gender: str | None) -> str:
    """Validate gender against configured choices ('Male', 'Female', 'Other')."""
    return _validate_choice(gender, GENDERS, "Gender", "gender")


def validate_date(
    date_str: str | None,
    field_label: str = "Date",
    field_name: str = "date",
    allow_future: bool = True,
) -> str:
    """Validate an ISO-8601 date string (`YYYY-MM-DD`)."""
    cleaned = validate_non_empty(date_str, field_label, field_name)
    try:
        parsed = date.fromisoformat(cleaned)
    except ValueError as exc:
        raise ValidationError(
            f"{field_label} must be a valid date in YYYY-MM-DD format.",
            field=field_name,
        ) from exc

    if not allow_future and parsed > date.today():
        raise ValidationError(
            f"{field_label} cannot be in the future.",
            field=field_name,
        )
    return parsed.isoformat()


def validate_date_of_birth(dob: str | None) -> str:
    """Validate a student's date of birth (YYYY-MM-DD, not in the future)."""
    return validate_date(
        dob,
        field_label="Date of birth",
        field_name="date_of_birth",
        allow_future=False,
    )


def validate_attendance_status(status: str | None) -> str:
    """Validate attendance status ('Present', 'Absent', or 'Late')."""
    return _validate_choice(status, ATTENDANCE_STATUSES, "Attendance status", "status")


def validate_exam_type(exam_type: str | None) -> str:
    """Validate exam type against configured assessment categories."""
    return _validate_choice(exam_type, EXAM_TYPES, "Exam type", "exam_type")


def validate_marks(
    marks_obtained: float | int | str | None,
    max_marks: float | int | str | None,
) -> tuple[float, float]:
    """Validate obtained marks and maximum marks, ensuring 0 <= obtained <= max > 0."""
    obtained = _parse_finite_float(marks_obtained, "Marks obtained", "marks_obtained")
    maximum = _parse_finite_float(max_marks, "Maximum marks", "max_marks")

    if maximum <= 0:
        raise ValidationError("Maximum marks must be greater than 0.", field="max_marks")
    if obtained < 0:
        raise ValidationError("Marks obtained cannot be negative.", field="marks_obtained")
    if obtained > maximum:
        raise ValidationError(
            f"Marks obtained ({obtained:g}) cannot exceed maximum marks ({maximum:g}).",
            field="marks_obtained",
        )
    return round(obtained, 2), round(maximum, 2)


def validate_subject_code(subject_code: str | None) -> str:
    """Validate and normalize a course/subject code (uppercased)."""
    cleaned = validate_non_empty(subject_code, "Subject code", "subject_code").upper()
    if not _SUBJECT_CODE_PATTERN.fullmatch(cleaned):
        raise ValidationError(
            "Subject code must be 2-15 characters (letters, digits, '-' or '_').",
            field="subject_code",
        )
    return cleaned


def validate_subject_name(subject_name: str | None) -> str:
    """Validate and normalize a subject name."""
    cleaned = " ".join(validate_non_empty(subject_name, "Subject name", "subject_name").split())
    if len(cleaned) < 2 or len(cleaned) > 120:
        raise ValidationError(
            "Subject name must be between 2 and 120 characters.",
            field="subject_name",
        )
    return cleaned


def validate_credits(credits: int | str | None) -> int:
    """Validate subject credit hours (integer between 1 and 6)."""
    return _parse_int_in_range(credits, 1, 6, "Credits", "credits")


def _parse_int_in_range(
    value: int | str | None,
    min_value: int,
    max_value: int,
    field_label: str,
    field_name: str,
) -> int:
    """Parse an integer within an inclusive range or raise ValidationError."""
    if isinstance(value, bool) or value is None or str(value).strip() == "":
        raise ValidationError(f"{field_label} is required ({min_value} to {max_value}).", field=field_name)
    try:
        parsed = int(str(value).strip())
    except ValueError as exc:
        raise ValidationError(
            f"{field_label} must be a whole number between {min_value} and {max_value}.",
            field=field_name,
        ) from exc

    if not min_value <= parsed <= max_value:
        raise ValidationError(
            f"{field_label} must be between {min_value} and {max_value}.",
            field=field_name,
        )
    return parsed


def _parse_finite_float(
    value: float | int | str | None,
    field_label: str,
    field_name: str,
) -> float:
    """Parse a numeric value into a finite float or raise ValidationError."""
    if isinstance(value, bool) or value is None or str(value).strip() == "":
        raise ValidationError(f"{field_label} is required.", field=field_name)
    try:
        parsed = float(str(value).strip())
    except ValueError as exc:
        raise ValidationError(f"{field_label} must be a valid number.", field=field_name) from exc

    if not math.isfinite(parsed):
        raise ValidationError(f"{field_label} must be a finite number.", field=field_name)
    return parsed
