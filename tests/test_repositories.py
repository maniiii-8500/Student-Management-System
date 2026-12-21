"""Unit tests for all SQLite data access repositories."""

from pathlib import Path
import tempfile
import unittest

from src.database.schema import initialize_database
from src.models.entities import AttendanceRecord, MarkRecord, Student, Subject
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.marks_repository import MarksRepository
from src.repositories.student_repository import StudentRepository
from src.repositories.subject_repository import SubjectRepository
from src.utils.exceptions import (
    DuplicateRecordError,
    RecordNotFoundError,
    ValidationError,
)


class TestRepositories(unittest.TestCase):
    """Integration-style unit tests backed by a clean temporary SQLite database."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "test_sms.db"
        initialize_database(self.db_path)

        self.student_repo = StudentRepository(self.db_path)
        self.subject_repo = SubjectRepository(self.db_path)
        self.attendance_repo = AttendanceRepository(self.db_path)
        self.marks_repo = MarksRepository(self.db_path)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def _create_sample_student(
        self,
        roll: str = "24AIDS001",
        name: str = "Aarav Sharma",
        email: str = "aarav@college.edu",
        department: str = "AI & Data Science",
        semester: int = 5,
    ) -> Student:
        return self.student_repo.create(
            Student(
                roll_number=roll,
                full_name=name,
                email=email,
                phone="9876543210",
                department=department,
                semester=semester,
                gender="Male",
                date_of_birth="2005-04-12",
            )
        )

    def test_empty_database_queries(self) -> None:
        self.assertEqual(self.student_repo.get_all(), [])
        self.assertIsNone(self.student_repo.get_by_id(1))
        self.assertEqual(self.student_repo.search("Aarav"), [])
        self.assertEqual(self.attendance_repo.get_by_student(1), [])
        self.assertEqual(self.attendance_repo.calculate_attendance_percentage(1), 0.0)
        self.assertEqual(self.marks_repo.get_by_student(1), [])
        self.assertEqual(self.marks_repo.get_subject_wise_percentages(1), [])

    def test_student_crud_search_filter_and_duplicates(self) -> None:
        s1 = self._create_sample_student()
        s2 = self._create_sample_student(
            roll="24CSE002",
            name="Diya Nair",
            email="diya@college.edu",
            department="Computer Science & Engineering",
            semester=3,
        )
        self.assertIsNotNone(s1.id)
        self.assertEqual(len(self.student_repo.get_all()), 2)
        self.assertEqual(self.student_repo.get_by_id(s1.id).roll_number, "24AIDS001")

        # Duplicate checks
        self.assertTrue(self.student_repo.roll_number_exists("24aids001"))
        self.assertFalse(self.student_repo.roll_number_exists("24aids001", exclude_student_id=s1.id))
        self.assertTrue(self.student_repo.email_exists("DIYA@COLLEGE.EDU"))

        with self.assertRaises(DuplicateRecordError):
            self._create_sample_student(roll="24AIDS001", email="unique@college.edu")
        with self.assertRaises(DuplicateRecordError):
            self._create_sample_student(roll="24AIDS099", email="aarav@college.edu")

        # Search by name, roll, email
        self.assertEqual(len(self.student_repo.search("diya")), 1)
        self.assertEqual(len(self.student_repo.search("24AIDS001")), 1)
        self.assertEqual(len(self.student_repo.search("aarav@college")), 1)
        self.assertEqual(len(self.student_repo.search("")), 2)

        # Filter by department and semester
        self.assertEqual(
            len(self.student_repo.filter_by_department_and_semester("AI & Data Science", 5)),
            1,
        )
        self.assertEqual(
            len(self.student_repo.filter_by_department_and_semester(semester=3)),
            1,
        )

        # Update student
        s1.full_name = "Aarav V. Sharma"
        s1.semester = 6
        updated = self.student_repo.update(s1)
        self.assertEqual(updated.full_name, "Aarav V. Sharma")
        self.assertEqual(updated.semester, 6)

        with self.assertRaises(RecordNotFoundError):
            self.student_repo.update(
                Student("X", "Nobody", "n@b.com", "9876543210", "AI & Data Science", 1, "Other", "2005-01-01", id=9999)
            )

        # Delete student
        self.assertTrue(self.student_repo.delete(s2.id))
        self.assertFalse(self.student_repo.delete(s2.id))
        self.assertEqual(len(self.student_repo.get_all()), 1)

    def test_subject_crud_and_safe_delete(self) -> None:
        seeded = self.subject_repo.get_all()
        self.assertEqual(len(seeded), 8)
        self.assertGreaterEqual(len(self.subject_repo.get_by_semester(5)), 2)

        created = self.subject_repo.create(
            Subject(subject_code="AI701", subject_name="NLP", semester=7, credits=3)
        )
        self.assertIsNotNone(created.id)
        self.assertEqual(self.subject_repo.get_by_id(created.id).subject_name, "NLP")

        with self.assertRaises(DuplicateRecordError):
            self.subject_repo.create(Subject("AI701", "Duplicate NLP", 7, 3))

        created.credits = 4
        self.assertEqual(self.subject_repo.update(created).credits, 4)

        # Link an attendance entry to `created` subject and verify safe delete blocks it
        student = self._create_sample_student()
        self.attendance_repo.record_attendance(
            AttendanceRecord(student.id, created.id, "2026-12-10", "Present")
        )
        with self.assertRaises(ValidationError):
            self.subject_repo.delete(created.id)

        # Force delete succeeds
        self.assertTrue(self.subject_repo.delete(created.id, force=True))

    def test_attendance_crud_duplicates_fks_and_percentage(self) -> None:
        student = self._create_sample_student()
        subjects = self.subject_repo.get_all()
        sub1, sub2 = subjects[0], subjects[1]

        rec1 = self.attendance_repo.record_attendance(
            AttendanceRecord(student.id, sub1.id, "2026-12-01", "Present")
        )
        self.attendance_repo.record_attendance(
            AttendanceRecord(student.id, sub1.id, "2026-12-02", "Absent")
        )
        self.attendance_repo.record_attendance(
            AttendanceRecord(student.id, sub1.id, "2026-12-03", "Late", "Traffic")
        )
        self.attendance_repo.record_attendance(
            AttendanceRecord(student.id, sub2.id, "2026-12-03", "Present")
        )

        # Duplicate record rejected
        with self.assertRaises(DuplicateRecordError):
            self.attendance_repo.record_attendance(
                AttendanceRecord(student.id, sub1.id, "2026-12-01", "Absent")
            )

        # Invalid foreign key rejected
        with self.assertRaises(RecordNotFoundError):
            self.attendance_repo.record_attendance(
                AttendanceRecord(9999, sub1.id, "2026-12-04", "Present")
            )

        # Queries
        self.assertEqual(len(self.attendance_repo.get_by_student(student.id)), 4)
        self.assertEqual(len(self.attendance_repo.get_by_student(student.id, sub1.id)), 3)
        self.assertEqual(len(self.attendance_repo.get_by_subject(sub1.id, "2026-12-02")), 1)
        self.assertEqual(
            len(self.attendance_repo.get_by_date_range("2026-12-01", "2026-12-02", student.id)),
            2,
        )

        # Percentage: 3 entries in sub1 -> 1 Present, 1 Absent, 1 Late
        self.assertEqual(self.attendance_repo.calculate_attendance_percentage(student.id, sub1.id, late_weight=1.0), 66.67)
        self.assertEqual(self.attendance_repo.calculate_attendance_percentage(student.id, sub1.id, late_weight=0.5), 50.0)

        # Update attendance
        rec1.status = "Absent"
        updated = self.attendance_repo.update(rec1)
        self.assertEqual(updated.status, "Absent")

        # Upsert bulk atomically updates existing & inserts new
        upserted = self.attendance_repo.upsert_bulk_attendance(
            [
                AttendanceRecord(student.id, sub1.id, "2026-12-01", "Present"),
                AttendanceRecord(student.id, sub1.id, "2026-12-04", "Present"),
            ]
        )
        self.assertEqual(len(upserted), 2)
        self.assertEqual(len(self.attendance_repo.get_by_student(student.id, sub1.id)), 4)

    def test_marks_crud_fks_and_subject_percentages(self) -> None:
        student = self._create_sample_student()
        subjects = self.subject_repo.get_all()
        sub1, sub2 = subjects[0], subjects[1]

        m1 = self.marks_repo.record_marks(MarkRecord(student.id, sub1.id, "Internal 1", 20.0, 25.0))
        m2 = self.marks_repo.record_marks(MarkRecord(student.id, sub1.id, "End Semester", 70.0, 75.0))
        self.marks_repo.record_marks(MarkRecord(student.id, sub2.id, "Lab", 45.0, 50.0))

        # Duplicate mark entry rejected
        with self.assertRaises(DuplicateRecordError):
            self.marks_repo.record_marks(MarkRecord(student.id, sub1.id, "Internal 1", 21.0, 25.0))

        # Invalid foreign key rejected
        with self.assertRaises(RecordNotFoundError):
            self.marks_repo.record_marks(MarkRecord(student.id, 9999, "Lab", 20.0, 25.0))

        self.assertEqual(len(self.marks_repo.get_by_student(student.id)), 3)
        self.assertEqual(len(self.marks_repo.get_by_subject(sub1.id, "Internal 1")), 1)

        # Subject-wise percentage: sub1 = (20+70)/(25+75) = 90.0%, sub2 = 45/50 = 90.0%
        summary = self.marks_repo.get_subject_wise_percentages(student.id)
        self.assertEqual(len(summary), 2)
        self.assertEqual(summary[0]["percentage"], 90.0)
        self.assertEqual(summary[1]["percentage"], 90.0)

        # Update and delete marks
        m1.marks_obtained = 25.0
        updated = self.marks_repo.update(m1)
        self.assertEqual(updated.marks_obtained, 25.0)
        summary_after_update = self.marks_repo.get_subject_wise_percentages(student.id)
        self.assertEqual(summary_after_update[0]["percentage"], 95.0)

        self.assertTrue(self.marks_repo.delete(m2.id))
        self.assertFalse(self.marks_repo.delete(m2.id))

        # Student delete cascades to remaining marks & attendance
        self.student_repo.delete(student.id)
        self.assertEqual(self.marks_repo.get_by_student(student.id), [])


if __name__ == "__main__":
    unittest.main()
