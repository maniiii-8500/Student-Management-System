"""Business logic service for institutional dashboards, summaries, and reports."""

from collections import defaultdict
from pathlib import Path

from src.config import (
    ACADEMIC_WARNING_THRESHOLD,
    ATTENDANCE_ELIGIBILITY_THRESHOLD,
    DB_PATH,
)
from src.models.entities import Student
from src.repositories.student_repository import StudentRepository
from src.repositories.subject_repository import SubjectRepository
from src.services.academic_service import AcademicService
from src.services.attendance_service import AttendanceService
from src.utils.exceptions import RecordNotFoundError, ValidationError


class AnalyticsService:
    """Aggregates attendance and academic metrics for dashboards and student reports."""

    def __init__(
        self,
        db_path: Path | str = DB_PATH,
        student_repo: StudentRepository | None = None,
        subject_repo: SubjectRepository | None = None,
        attendance_service: AttendanceService | None = None,
        academic_service: AcademicService | None = None,
    ) -> None:
        self.student_repo = student_repo or StudentRepository(db_path)
        self.subject_repo = subject_repo or SubjectRepository(db_path)
        self.attendance_service = attendance_service or AttendanceService(db_path)
        self.academic_service = academic_service or AcademicService(db_path)

    def _collect_student_profiles(self) -> list[dict[str, object]]:
        """Build combined attendance and academic snapshot for every registered student."""
        profiles: list[dict[str, object]] = []
        for student in self.student_repo.get_all():
            attendance = self.attendance_service.get_student_attendance_summary(student.id)
            academic = self.academic_service.get_student_academic_summary(student.id)
            profiles.append(
                {
                    "student": student,
                    "attendance": attendance,
                    "academic": academic,
                }
            )
        return profiles

    @staticmethod
    def _summarize_group(
        group_key: str,
        group_value: object,
        profiles: list[dict[str, object]],
    ) -> dict[str, object]:
        """Aggregate attendance, academic percentage, CGPA, and risk counts for a group."""
        attendance_values = [
            float(p["attendance"]["percentage"])
            for p in profiles
            if int(p["attendance"]["total_classes"]) > 0
        ]
        academic_values = [
            float(p["academic"]["overall_percentage"])
            for p in profiles
            if int(p["academic"]["subject_count"]) > 0
        ]
        cgpa_values = [
            float(p["academic"]["cgpa"])
            for p in profiles
            if int(p["academic"]["subject_count"]) > 0
        ]

        at_risk_count = sum(
            1
            for p in profiles
            if bool(p["attendance"]["below_eligibility"]) or bool(p["academic"]["at_risk"])
        )

        return {
            group_key: group_value,
            "student_count": len(profiles),
            "average_attendance": (
                round(sum(attendance_values) / len(attendance_values), 2)
                if attendance_values
                else 0.0
            ),
            "average_percentage": (
                round(sum(academic_values) / len(academic_values), 2)
                if academic_values
                else 0.0
            ),
            "average_cgpa": (
                round(sum(cgpa_values) / len(cgpa_values), 2) if cgpa_values else 0.0
            ),
            "at_risk_count": at_risk_count,
        }

    def get_overall_statistics(self) -> dict[str, object]:
        """Return system-wide counts, averages, and risk totals for the dashboard."""
        profiles = self._collect_student_profiles()
        subjects = self.subject_repo.get_all()
        if not profiles:
            return {
                "total_students": 0,
                "total_subjects": len(subjects),
                "students_with_attendance": 0,
                "students_with_marks": 0,
                "average_attendance_percentage": 0.0,
                "average_academic_percentage": 0.0,
                "average_cgpa": 0.0,
                "attendance_risk_count": 0,
                "academic_risk_count": 0,
                "total_at_risk_students": 0,
            }

        summary = self._summarize_group("scope", "overall", profiles)
        students_with_attendance = sum(
            1 for p in profiles if int(p["attendance"]["total_classes"]) > 0
        )
        students_with_marks = sum(
            1 for p in profiles if int(p["academic"]["subject_count"]) > 0
        )
        attendance_risk_count = sum(
            1 for p in profiles if bool(p["attendance"]["below_eligibility"])
        )
        academic_risk_count = sum(
            1 for p in profiles if bool(p["academic"]["at_risk"])
        )

        return {
            "total_students": len(profiles),
            "total_subjects": len(subjects),
            "students_with_attendance": students_with_attendance,
            "students_with_marks": students_with_marks,
            "average_attendance_percentage": summary["average_attendance"],
            "average_academic_percentage": summary["average_percentage"],
            "average_cgpa": summary["average_cgpa"],
            "attendance_risk_count": attendance_risk_count,
            "academic_risk_count": academic_risk_count,
            "total_at_risk_students": summary["at_risk_count"],
        }

    def get_department_summary(self) -> list[dict[str, object]]:
        """Generate performance and risk summaries grouped by department."""
        grouped: dict[str, list[dict[str, object]]] = defaultdict(list)
        for profile in self._collect_student_profiles():
            student: Student = profile["student"]  # type: ignore[assignment]
            grouped[student.department].append(profile)

        return [
            self._summarize_group("department", dept, grouped[dept])
            for dept in sorted(grouped)
        ]

    def get_semester_summary(self) -> list[dict[str, object]]:
        """Generate performance and risk summaries grouped by semester."""
        grouped: dict[int, list[dict[str, object]]] = defaultdict(list)
        for profile in self._collect_student_profiles():
            student: Student = profile["student"]  # type: ignore[assignment]
            grouped[student.semester].append(profile)

        return [
            self._summarize_group("semester", sem, grouped[sem])
            for sem in sorted(grouped)
        ]

    def get_top_performing_students(self, limit: int = 5) -> list[dict[str, object]]:
        """Return top-performing assessed students ranked by CGPA and overall percentage."""
        if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
            raise ValidationError("Limit must be a positive whole number.", field="limit")

        assessed = [
            profile
            for profile in self._collect_student_profiles()
            if int(profile["academic"]["subject_count"]) > 0
        ]
        assessed.sort(
            key=lambda p: (
                float(p["academic"]["cgpa"]),
                float(p["academic"]["overall_percentage"]),
                float(p["attendance"]["percentage"]),
                -(p["student"].id or 0),
            ),
            reverse=True,
        )

        ranked: list[dict[str, object]] = []
        for idx, profile in enumerate(assessed[:limit], start=1):
            student: Student = profile["student"]  # type: ignore[assignment]
            academic: dict[str, object] = profile["academic"]  # type: ignore[assignment]
            attendance: dict[str, object] = profile["attendance"]  # type: ignore[assignment]
            ranked.append(
                {
                    "rank": idx,
                    "student": student,
                    "cgpa": academic["cgpa"],
                    "overall_percentage": academic["overall_percentage"],
                    "overall_grade": academic["overall_grade"],
                    "attendance_percentage": attendance["percentage"],
                }
            )
        return ranked

    def get_risk_report(
        self,
        attendance_threshold: float = ATTENDANCE_ELIGIBILITY_THRESHOLD,
        academic_threshold: float = ACADEMIC_WARNING_THRESHOLD,
    ) -> dict[str, list[dict[str, object]]]:
        """Identify students flagged for attendance risk, academic risk, or either."""
        attendance_risk = self.attendance_service.get_students_below_threshold(attendance_threshold)
        academic_risk = self.academic_service.get_students_at_academic_risk(academic_threshold)

        combined_map: dict[int, dict[str, object]] = {}
        for item in attendance_risk:
            student: Student = item["student"]  # type: ignore[assignment]
            combined_map[student.id] = {
                "student": student,
                "attendance_percentage": item["percentage"],
                "attendance_risk": item["risk_level"],
                "academic_percentage": None,
                "academic_risk": "Not Flagged",
            }
        for item in academic_risk:
            student = item["student"]  # type: ignore[assignment]
            existing = combined_map.setdefault(
                student.id,
                {
                    "student": student,
                    "attendance_percentage": None,
                    "attendance_risk": "Not Flagged",
                    "academic_percentage": None,
                    "academic_risk": "Not Flagged",
                },
            )
            existing["academic_percentage"] = item["overall_percentage"]
            existing["academic_risk"] = item["risk_level"]

        return {
            "attendance_risk": attendance_risk,
            "academic_risk": academic_risk,
            "combined_risk": list(combined_map.values()),
        }

    def get_student_performance_report(self, student_id: int) -> dict[str, object]:
        """Build a comprehensive performance report for a single student."""
        student = self.student_repo.get_by_id(student_id)
        if student is None:
            raise RecordNotFoundError(f"Student with ID {student_id} was not found.")

        attendance_summary = self.attendance_service.get_student_attendance_summary(student_id)
        subject_attendance = self.attendance_service.get_student_subject_wise_attendance(student_id)
        academic_summary = self.academic_service.get_student_academic_summary(student_id)

        return {
            "student": student,
            "attendance_summary": attendance_summary,
            "subject_attendance": subject_attendance,
            "academic_summary": academic_summary,
            "at_attendance_risk": bool(attendance_summary["below_eligibility"]),
            "at_academic_risk": bool(academic_summary["at_risk"]),
        }
