"""Unit tests for input validation helpers in src/utils/validators.py."""

from datetime import date, timedelta
import unittest

from src.utils.exceptions import ValidationError
from src.utils.validators import (
    validate_attendance_status,
    validate_credits,
    validate_date,
    validate_date_of_birth,
    validate_department,
    validate_email,
    validate_exam_type,
    validate_full_name,
    validate_gender,
    validate_marks,
    validate_phone,
    validate_roll_number,
    validate_semester,
    validate_subject_code,
    validate_subject_name,
)


class TestValidators(unittest.TestCase):
    """Covers valid and invalid edge cases for all domain input validators."""

    def test_validate_full_name(self) -> None:
        self.assertEqual(validate_full_name("  aarav   sharma "), "aarav sharma")
        self.assertEqual(validate_full_name("Dr. A. P. J. Abdul-Kalam"), "Dr. A. P. J. Abdul-Kalam")
        for bad in ("", "   ", "A", "12345", "Aarav@123"):
            with self.assertRaises(ValidationError):
                validate_full_name(bad)

    def test_validate_roll_number(self) -> None:
        self.assertEqual(validate_roll_number(" 24aids001 "), "24AIDS001")
        self.assertEqual(validate_roll_number("ai-2024_09"), "AI-2024_09")
        for bad in ("", "A1", "24 AIDS 001", "A" * 25):
            with self.assertRaises(ValidationError):
                validate_roll_number(bad)

    def test_validate_email(self) -> None:
        self.assertEqual(validate_email("  Student.One@College.EDU "), "student.one@college.edu")
        for bad in ("", "invalid-email", "user@", "@domain.com", "user@domain"):
            with self.assertRaises(ValidationError):
                validate_email(bad)

    def test_validate_phone(self) -> None:
        self.assertEqual(validate_phone("98765 43210"), "9876543210")
        self.assertEqual(validate_phone("+91-9876543210"), "+919876543210")
        for bad in ("", "12345", "abcdefghij", "1" * 16):
            with self.assertRaises(ValidationError):
                validate_phone(bad)

    def test_validate_department_and_gender_and_choices(self) -> None:
        self.assertEqual(validate_department("ai & data science"), "AI & Data Science")
        self.assertEqual(validate_gender("female"), "Female")
        self.assertEqual(validate_attendance_status("late"), "Late")
        self.assertEqual(validate_exam_type("internal 1"), "Internal 1")

        with self.assertRaises(ValidationError):
            validate_department("Mechanical Engineering")
        with self.assertRaises(ValidationError):
            validate_gender("Unknown")
        with self.assertRaises(ValidationError):
            validate_attendance_status("Excused")
        with self.assertRaises(ValidationError):
            validate_exam_type("Quiz")

    def test_validate_semester_and_credits(self) -> None:
        self.assertEqual(validate_semester("5"), 5)
        self.assertEqual(validate_semester(1), 1)
        self.assertEqual(validate_credits("4"), 4)

        for bad_sem in ("", None, True, 0, 9, "abc"):
            with self.assertRaises(ValidationError):
                validate_semester(bad_sem)
        for bad_credit in ("", None, False, 0, 7, "xyz"):
            with self.assertRaises(ValidationError):
                validate_credits(bad_credit)

    def test_validate_dates(self) -> None:
        self.assertEqual(validate_date("2026-12-11"), "2026-12-11")
        self.assertEqual(validate_date_of_birth("2005-05-20"), "2005-05-20")

        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaises(ValidationError):
            validate_date_of_birth(tomorrow)
        with self.assertRaises(ValidationError):
            validate_date("11-12-2026")

    def test_validate_marks(self) -> None:
        self.assertEqual(validate_marks("22.5", "25"), (22.5, 25.0))
        self.assertEqual(validate_marks(0, 100), (0.0, 100.0))

        for bad_pair in ((-1, 100), (26, 25), (10, 0), (10, -5), ("abc", 100), (float("nan"), 100), (True, 100)):
            with self.assertRaises(ValidationError):
                validate_marks(*bad_pair)

    def test_validate_subject_fields(self) -> None:
        self.assertEqual(validate_subject_code(" ai502 "), "AI502")
        self.assertEqual(validate_subject_name("  Machine   Learning "), "Machine Learning")
        with self.assertRaises(ValidationError):
            validate_subject_code("A")
        with self.assertRaises(ValidationError):
            validate_subject_name("X")


if __name__ == "__main__":
    unittest.main()
