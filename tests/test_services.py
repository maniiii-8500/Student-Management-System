"""Unit tests for the Phase 4 service layer."""

import csv
from datetime import date, timedelta
from pathlib import Path
import tempfile
import unittest

from src.config import LATE_ATTENDANCE_WEIGHT
from src.database.schema import initialize_database
from src.repositories.subject_repository import SubjectRepository
from src.services.academic_service import AcademicService
from src.services.analytics_service import AnalyticsService
from src.services.attendance_service import AttendanceService
from src.services.export_service import ExportService
from src.services.student_service import StudentService
from src.utils.exceptions import (
    DuplicateRecordError,
    ExportError,
    RecordNotFoundError,
    ValidationError,
)


class TestServices(unittest.TestCase):
    """Covers Student, Attendance, Academic, Analytics, and Export services."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp_dir.name)
        self.db_path = self.tmp_path / "test_services.db"
        initialize_database(self.db_path)

        self.subject_repo = SubjectRepository(self.db_path)
        self.student_service = StudentService(self.db_path)
        self.attendance_service = AttendanceService(self.db_path)
        self.academic_service = AcademicService(self.db_path)
        self.analytics_service = AnalyticsService(self.db_path)
        self.export_service = ExportService(self.db_path)

    def tearDown(self) -> None:
        self._tmp_dir.cleanup()

    def _register_sample(
        self,
        roll: str = "24AIDS001",
        name: str = "Aarav Sharma",
        email: str = "aarav@college.edu",
        department: str = "AI & Data Science",
        semester: int = 5,
    ):
        return self.student_service.register_student(
            roll_number=roll,
            full_name=name,
            email=email,
            phone="9876543210",
            department=department,
            semester=semester,
            gender="Male",
            date_of_birth="2005-03-14",
        )

    def test_empty_database_analytics_and_missing_records(self) -> None:
        stats = self.analytics_service.get_overall_statistics()
        self.assertEqual(stats["total_students"], 0)
        self.assertEqual(stats["total_subjects"], 8)
        self.assertEqual(stats["average_attendance_percentage"], 0.0)
        self.assertEqual(stats["average_cgpa"], 0.0)
        self.assertEqual(self.analytics_service.get_department_summary(), [])
        self.assertEqual(self.analytics_service.get_semester_summary(), [])
        self.assertEqual(self.analytics_service.get_top_performing_students(), [])

        with self.assertRaises(RecordNotFoundError):
            self.student_service.get_student_by_id(999)
        with self.assertRaises(RecordNotFoundError):
            self.analytics_service.get_student_performance_report(999)

    def test_student_service_validation_duplicates_update_and_delete(self) -> None:
        with self.assertRaises(ValidationError):
            self.student_service.register_student(
                "X", "A", "bad-email", "123", "AI & Data Science", 5, "Male", "2005-01-01"
            )

        s1 = self._register_sample()
        self.assertEqual(s1.roll_number, "24AIDS001")

        # Duplicate roll number and duplicate email blocked
        with self.assertRaises(DuplicateRecordError):
            self._register_sample(roll="24aids001", email="other@college.edu")
        with self.assertRaises(DuplicateRecordError):
            self._register_sample(roll="24AIDS002", email="AARAV@COLLEGE.EDU")

        s2 = self._register_sample(
            roll="24CSE002",
            name="Diya Nair",
            email="diya@college.edu",
            department="Computer Science & Engineering",
            semester=3,
        )

        # Search and filter
        self.assertEqual(len(self.student_service.search_students("diya")), 1)
        self.assertEqual(
            len(self.student_service.search_and_filter_students("aarav", "AI & Data Science", 5)),
            1,
        )

        # Update own email/roll without false duplicate error; conflict with s2 blocked
        updated = self.student_service.update_student(
            s1.id,
            "24AIDS001",
            "Aarav V. Sharma",
            "aarav@college.edu",
            "9876543210",
            "AI & Data Science",
            6,
            "Male",
            "2005-03-14",
        )
        self.assertEqual(updated.semester, 6)

        with self.assertRaises(DuplicateRecordError):
            self.student_service.update_student(
                s1.id,
                "24CSE002",
                "Aarav",
                "aarav@college.edu",
                "9876543210",
                "AI & Data Science",
                6,
                "Male",
                "2005-03-14",
            )

        self.assertTrue(self.student_service.delete_student(s2.id))
        with self.assertRaises(RecordNotFoundError):
            self.student_service.delete_student(s2.id)

    def test_attendance_service_calculations_bulk_and_risk(self) -> None:
        s1 = self._register_sample(roll="24AIDS001", email="s1@college.edu")
        s2 = self._register_sample(roll="24AIDS002", name="Meera", email="s2@college.edu")
        sub = self.subject_repo.get_by_semester(5)[0]

        # Future attendance date rejected
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        with self.assertRaises(ValidationError):
            self.attendance_service.record_attendance(s1.id, sub.id, tomorrow, "Present")

        # s1: 3 Present, 1 Absent => 75.0% (Eligible, Warning since < 80%)
        for day, status in [
            ("2026-12-01", "Present"),
            ("2026-12-02", "Present"),
            ("2026-12-03", "Present"),
            ("2026-12-04", "Absent"),
        ]:
            self.attendance_service.record_attendance(s1.id, sub.id, day, status)

        summary_s1 = self.attendance_service.get_student_attendance_summary(s1.id)
        self.assertEqual(summary_s1["percentage"], 75.0)
        self.assertTrue(summary_s1["is_eligible"])
        self.assertEqual(summary_s1["risk_level"], "Warning")
        self.assertEqual(summary_s1["late_weight"], LATE_ATTENDANCE_WEIGHT)

        # Bulk attendance for s2: 1 Present, 1 Late, 2 Absent => (1 + 1*1.0)/4 = 50.0% (Critical)
        self.attendance_service.record_bulk_attendance(
            sub.id,
            "2026-12-01",
            [{"student_id": s2.id, "status": "Present"}],
        )
        self.attendance_service.record_bulk_attendance(
            sub.id,
            "2026-12-02",
            [{"student_id": s2.id, "status": "Late"}],
        )
        self.attendance_service.record_bulk_attendance(
            sub.id,
            "2026-12-03",
            [{"student_id": s2.id, "status": "Absent"}],
        )
        self.attendance_service.record_bulk_attendance(
            sub.id,
            "2026-12-04",
            [{"student_id": s2.id, "status": "Absent"}],
        )

        at_risk = self.attendance_service.get_students_below_threshold()
        self.assertEqual(len(at_risk), 1)
        self.assertEqual(at_risk[0]["student"].id, s2.id)
        self.assertEqual(at_risk[0]["risk_level"], "Critical")

        subj_summary = self.attendance_service.get_subject_attendance_summary(sub.id)
        self.assertEqual(subj_summary["total_records"], 8)

    def test_academic_service_grades_sgpa_cgpa_and_risk(self) -> None:
        student = self._register_sample(semester=5)
        sem5_subjects = self.subject_repo.get_by_semester(5)
        # AI501 (Data Mining, 3 credits), AI502 (Machine Learning, 4 credits)
        sub_dm = next(s for s in sem5_subjects if s.subject_code == "AI501")
        sub_ml = next(s for s in sem5_subjects if s.subject_code == "AI502")
        sub_dl = self.subject_repo.get_by_semester(6)[0]  # AI601 (Deep Learning, Sem 6, 4 credits)

        # AI501: 92/100 -> O (10.0 GP, 3 credits)
        # AI502: 74/100 -> A (8.0 GP, 4 credits)
        # Sem 5 SGPA = (10*3 + 8*4) / (3+4) = 62 / 7 = 8.86
        self.academic_service.record_marks(student.id, sub_dm.id, "End Semester", 92, 100)
        self.academic_service.record_marks(student.id, sub_ml.id, "End Semester", 74, 100)
        # AI601 (Sem 6): 35/100 -> F (0.0 GP, 4 credits)
        self.academic_service.record_marks(student.id, sub_dl.id, "End Semester", 35, 100)

        self.assertEqual(self.academic_service.calculate_semester_gpa(student.id, 5), 8.86)
        self.assertEqual(self.academic_service.calculate_semester_gpa(student.id, 6), 0.0)
        # CGPA = (10*3 + 8*4 + 0*4) / (3+4+4) = 62 / 11 = 5.64
        self.assertEqual(self.academic_service.calculate_cgpa(student.id), 5.64)

        summary = self.academic_service.get_student_academic_summary(student.id)
        self.assertEqual(summary["overall_percentage"], 67.0)
        self.assertEqual(summary["overall_grade"], "B+")
        self.assertEqual(summary["failed_subject_count"], 1)

        # Academic risk student (< 40% -> Critical)
        risk_student = self._register_sample(roll="24AIDS009", name="Rohan", email="rohan@college.edu")
        self.academic_service.record_marks(risk_student.id, sub_ml.id, "End Semester", 32, 100)
        academic_risk = self.academic_service.get_students_at_academic_risk()
        self.assertEqual(len(academic_risk), 1)
        self.assertEqual(academic_risk[0]["student"].id, risk_student.id)
        self.assertEqual(academic_risk[0]["risk_level"], "Critical")

    def test_analytics_service_and_csv_exports(self) -> None:
        s1 = self._register_sample(roll="24AIDS001", name="Top Student", email="top@college.edu", semester=5)
        s2 = self._register_sample(
            roll="24CSE002",
            name="Risk Student",
            email="risk@college.edu",
            department="Computer Science & Engineering",
            semester=3,
        )
        sub_ml = self.subject_repo.get_by_semester(5)[1]
        sub_dbms = self.subject_repo.get_by_semester(3)[0]

        self.academic_service.record_marks(s1.id, sub_ml.id, "End Semester", 95, 100)
        self.academic_service.record_marks(s2.id, sub_dbms.id, "End Semester", 35, 100)
        self.attendance_service.record_attendance(s1.id, sub_ml.id, "2026-12-01", "Present")
        self.attendance_service.record_attendance(s2.id, sub_dbms.id, "2026-12-01", "Absent")

        overall = self.analytics_service.get_overall_statistics()
        self.assertEqual(overall["total_students"], 2)
        self.assertEqual(overall["attendance_risk_count"], 1)
        self.assertEqual(overall["academic_risk_count"], 1)
        self.assertEqual(len(self.analytics_service.get_department_summary()), 2)
        self.assertEqual(len(self.analytics_service.get_semester_summary()), 2)

        top = self.analytics_service.get_top_performing_students(limit=1)
        self.assertEqual(len(top), 1)
        self.assertEqual(top[0]["student"].id, s1.id)

        with self.assertRaises(ValidationError):
            self.analytics_service.get_top_performing_students(limit=0)

        # CSV Exports
        students_csv = self.export_service.export_students_csv(self.tmp_path / "exports" / "students.csv")
        attendance_csv = self.export_service.export_attendance_csv(self.tmp_path / "exports" / "attendance.csv")
        marks_csv = self.export_service.export_marks_csv(self.tmp_path / "exports" / "marks.csv")
        report_csv = self.export_service.export_student_performance_report_csv(
            s1.id, self.tmp_path / "exports" / "s1_report.csv"
        )

        for csv_path in (students_csv, attendance_csv, marks_csv, report_csv):
            self.assertTrue(csv_path.exists())
            with csv_path.open("r", encoding="utf-8") as handle:
                rows = list(csv.reader(handle))
                self.assertGreaterEqual(len(rows), 2)

        # Export error cases
        with self.assertRaises(ValidationError):
            self.export_service.export_students_csv("")
        with self.assertRaises(ValidationError):
            self.export_service.export_students_csv(self.tmp_path / "students.txt")
        with self.assertRaises(ExportError):
            self.export_service.export_students_csv(self.tmp_path)


if __name__ == "__main__":
    unittest.main()
