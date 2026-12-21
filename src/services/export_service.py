"""CSV export service using Python's standard library only."""

import csv
from pathlib import Path

from src.config import DB_PATH
from src.models.entities import Student
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.marks_repository import MarksRepository
from src.repositories.student_repository import StudentRepository
from src.repositories.subject_repository import SubjectRepository
from src.services.analytics_service import AnalyticsService
from src.utils.exceptions import ExportError, ValidationError
from src.utils.logger import setup_logger
from src.utils.validators import validate_date

logger = setup_logger("sms.export")


class ExportService:
    """Exports student, attendance, marks, and performance report data to CSV files."""

    def __init__(
        self,
        db_path: Path | str = DB_PATH,
        student_repo: StudentRepository | None = None,
        subject_repo: SubjectRepository | None = None,
        attendance_repo: AttendanceRepository | None = None,
        marks_repo: MarksRepository | None = None,
        analytics_service: AnalyticsService | None = None,
    ) -> None:
        self.student_repo = student_repo or StudentRepository(db_path)
        self.subject_repo = subject_repo or SubjectRepository(db_path)
        self.attendance_repo = attendance_repo or AttendanceRepository(db_path)
        self.marks_repo = marks_repo or MarksRepository(db_path)
        self.analytics_service = analytics_service or AnalyticsService(db_path)

    @staticmethod
    def _validate_output_path(file_path: Path | str) -> Path:
        """Ensure the export destination path is valid and ready for writing."""
        if file_path is None or (isinstance(file_path, str) and not file_path.strip()):
            raise ValidationError("Export file path is required.", field="file_path")

        destination = Path(str(file_path).strip())
        if destination.exists() and destination.is_dir():
            raise ExportError(f"Export path '{destination}' is a directory, expected a file path.")

        if destination.suffix.lower() != ".csv":
            raise ValidationError("Export file must have a '.csv' extension.", field="file_path")

        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            raise ExportError(f"Cannot create export directory '{destination.parent}': {exc}") from exc

        return destination

    def _write_csv(
        self,
        file_path: Path | str,
        headers: list[str],
        rows: list[list[object]],
    ) -> Path:
        """Write CSV headers and rows safely, converting I/O errors to ExportError."""
        destination = self._validate_output_path(file_path)
        try:
            with destination.open(mode="w", newline="", encoding="utf-8") as handle:
                writer = csv.writer(handle)
                writer.writerow(headers)
                writer.writerows(rows)
        except (OSError, csv.Error) as exc:
            logger.exception("Failed to export CSV to %s: %s", destination, exc)
            raise ExportError(f"Failed to export CSV file to '{destination}': {exc}") from exc

        return destination

    def export_students_csv(
        self,
        file_path: Path | str,
        students: list[Student] | None = None,
    ) -> Path:
        """Export student directory records to CSV."""
        records = students if students is not None else self.student_repo.get_all()
        headers = [
            "ID",
            "Roll Number",
            "Full Name",
            "Email",
            "Phone",
            "Department",
            "Semester",
            "Gender",
            "Date of Birth",
            "Created At",
        ]
        rows = [
            [
                s.id,
                s.roll_number,
                s.full_name,
                s.email,
                s.phone,
                s.department,
                s.semester,
                s.gender,
                s.date_of_birth,
                s.created_at or "",
            ]
            for s in records
        ]
        return self._write_csv(file_path, headers, rows)

    def export_attendance_csv(
        self,
        file_path: Path | str,
        student_id: int | None = None,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> Path:
        """Export attendance logs (enriched with student and subject details) to CSV."""
        students_by_id = {s.id: s for s in self.student_repo.get_all()}
        subjects_by_id = {sub.id: sub for sub in self.subject_repo.get_all()}

        if start_date is not None or end_date is not None:
            if start_date is None or end_date is None:
                raise ValidationError(
                    "Both start date and end date are required for a date range export.",
                    field="start_date",
                )
            start_iso = validate_date(start_date, "Start date", "start_date")
            end_iso = validate_date(end_date, "End date", "end_date")
            if start_iso > end_iso:
                raise ValidationError("Start date cannot be after end date.", field="start_date")
            records = self.attendance_repo.get_by_date_range(
                start_iso,
                end_iso,
                student_id=student_id,
            )
        elif student_id is not None:
            records = self.attendance_repo.get_by_student(student_id)
        else:
            records = []
            for student in students_by_id.values():
                if student.id is not None:
                    records.extend(self.attendance_repo.get_by_student(student.id))
            records.sort(key=lambda r: (r.attendance_date, r.student_id), reverse=True)

        headers = [
            "Record ID",
            "Date",
            "Roll Number",
            "Student Name",
            "Subject Code",
            "Subject Name",
            "Status",
            "Remarks",
        ]
        rows: list[list[object]] = []
        for rec in records:
            student = students_by_id.get(rec.student_id)
            subject = subjects_by_id.get(rec.subject_id)
            rows.append(
                [
                    rec.id,
                    rec.attendance_date,
                    student.roll_number if student else rec.student_id,
                    student.full_name if student else "",
                    subject.subject_code if subject else rec.subject_id,
                    subject.subject_name if subject else "",
                    rec.status,
                    rec.remarks,
                ]
            )
        return self._write_csv(file_path, headers, rows)

    def export_marks_csv(
        self,
        file_path: Path | str,
        student_id: int | None = None,
    ) -> Path:
        """Export academic marks records (enriched with student and subject info) to CSV."""
        students_by_id = {s.id: s for s in self.student_repo.get_all()}
        subjects_by_id = {sub.id: sub for sub in self.subject_repo.get_all()}

        if student_id is not None:
            records = self.marks_repo.get_by_student(student_id)
        else:
            records = []
            for student in students_by_id.values():
                if student.id is not None:
                    records.extend(self.marks_repo.get_by_student(student.id))

        headers = [
            "Mark ID",
            "Roll Number",
            "Student Name",
            "Subject Code",
            "Subject Name",
            "Semester",
            "Exam Type",
            "Marks Obtained",
            "Max Marks",
            "Percentage",
            "Recorded At",
        ]
        rows: list[list[object]] = []
        for mark in records:
            student = students_by_id.get(mark.student_id)
            subject = subjects_by_id.get(mark.subject_id)
            rows.append(
                [
                    mark.id,
                    student.roll_number if student else mark.student_id,
                    student.full_name if student else "",
                    subject.subject_code if subject else mark.subject_id,
                    subject.subject_name if subject else "",
                    subject.semester if subject else "",
                    mark.exam_type,
                    mark.marks_obtained,
                    mark.max_marks,
                    mark.percentage,
                    mark.recorded_at or "",
                ]
            )
        return self._write_csv(file_path, headers, rows)

    def export_student_performance_report_csv(
        self,
        student_id: int,
        file_path: Path | str,
    ) -> Path:
        """Export a complete student performance report (summary + subject breakdown) to CSV."""
        report = self.analytics_service.get_student_performance_report(student_id)
        student: Student = report["student"]  # type: ignore[assignment]
        att: dict[str, object] = report["attendance_summary"]  # type: ignore[assignment]
        acad: dict[str, object] = report["academic_summary"]  # type: ignore[assignment]
        subjects: list[dict[str, object]] = acad["subject_summaries"]  # type: ignore[assignment]

        headers = [
            "Section",
            "Subject Code / Metric",
            "Description",
            "Value / Score",
            "Grade / Status",
            "Details",
        ]
        rows: list[list[object]] = [
            ["Student", "Roll Number", student.full_name, student.roll_number, student.department, f"Semester {student.semester}"],
            ["Summary", "Attendance", "Overall Attendance %", att["percentage"], att["risk_level"], f"{att['present_count']}P / {att['absent_count']}A / {att['late_count']}L"],
            ["Summary", "Academics", "Overall Percentage & CGPA", f"{acad['overall_percentage']}% (CGPA: {acad['cgpa']})", acad["overall_grade"], acad["risk_level"]],
        ]

        for item in subjects:
            rows.append(
                [
                    "Subject Marks",
                    item["subject_code"],
                    item["subject_name"],
                    f"{item['total_obtained']} / {item['total_max']} ({item['percentage']}%)",
                    item["letter_grade"],
                    f"Credits: {item['credits']} | GP: {item['grade_points']}",
                ]
            )

        return self._write_csv(file_path, headers, rows)
