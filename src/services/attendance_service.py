"""Business logic service for attendance tracking and eligibility evaluation."""

from pathlib import Path

from src.config import (
    ATTENDANCE_ELIGIBILITY_THRESHOLD,
    ATTENDANCE_WARNING_THRESHOLD,
    DB_PATH,
    LATE_ATTENDANCE_WEIGHT,
)
from src.models.entities import AttendanceRecord, Student, Subject
from src.repositories.attendance_repository import AttendanceRepository
from src.repositories.student_repository import StudentRepository
from src.repositories.subject_repository import SubjectRepository
from src.utils.exceptions import RecordNotFoundError, ValidationError
from src.utils.validators import validate_attendance_status, validate_date


class AttendanceService:
    """Validates attendance operations, applies late weighting, and checks thresholds."""

    def __init__(
        self,
        db_path: Path | str = DB_PATH,
        attendance_repo: AttendanceRepository | None = None,
        student_repo: StudentRepository | None = None,
        subject_repo: SubjectRepository | None = None,
    ) -> None:
        self.attendance_repo = attendance_repo or AttendanceRepository(db_path)
        self.student_repo = student_repo or StudentRepository(db_path)
        self.subject_repo = subject_repo or SubjectRepository(db_path)

    def _require_student(self, student_id: int) -> Student:
        student = self.student_repo.get_by_id(student_id)
        if student is None:
            raise RecordNotFoundError(f"Student with ID {student_id} was not found.")
        return student

    def _require_subject(self, subject_id: int) -> Subject:
        subject = self.subject_repo.get_by_id(subject_id)
        if subject is None:
            raise RecordNotFoundError(f"Subject with ID {subject_id} was not found.")
        return subject

    def get_all_subjects(self) -> list[Subject]:
        """Return all curriculum subjects ordered by semester and code."""
        return self.subject_repo.get_all()

    @staticmethod
    def classify_attendance_risk(percentage: float, total_classes: int) -> str:
        """Classify attendance standing using configured eligibility & warning thresholds."""
        if total_classes == 0:
            return "No Data"
        if percentage < ATTENDANCE_ELIGIBILITY_THRESHOLD:
            return "Critical"
        if percentage < ATTENDANCE_WARNING_THRESHOLD:
            return "Warning"
        return "Good"

    def record_attendance(
        self,
        student_id: int,
        subject_id: int,
        attendance_date: str,
        status: str,
        remarks: str = "",
    ) -> AttendanceRecord:
        """Validate inputs and record a single attendance entry."""
        self._require_student(student_id)
        self._require_subject(subject_id)
        validated_date = validate_date(
            attendance_date,
            field_label="Attendance date",
            field_name="attendance_date",
            allow_future=False,
        )
        validated_status = validate_attendance_status(status)
        cleaned_remarks = remarks.strip() if isinstance(remarks, str) else ""

        return self.attendance_repo.record_attendance(
            AttendanceRecord(
                student_id=student_id,
                subject_id=subject_id,
                attendance_date=validated_date,
                status=validated_status,
                remarks=cleaned_remarks,
            )
        )

    def record_bulk_attendance(
        self,
        subject_id: int,
        attendance_date: str,
        entries: list[dict[str, object]],
    ) -> list[AttendanceRecord]:
        """Validate all entries upfront and save/update class attendance atomically."""
        self._require_subject(subject_id)
        validated_date = validate_date(
            attendance_date,
            field_label="Attendance date",
            field_name="attendance_date",
            allow_future=False,
        )
        if not entries:
            raise ValidationError("At least one student attendance entry is required.", field="entries")

        existing_ids = {student.id for student in self.student_repo.get_all()}
        validated_records: list[AttendanceRecord] = []
        seen_students: set[int] = set()

        for entry in entries:
            raw_student_id = entry.get("student_id")
            if isinstance(raw_student_id, bool) or not isinstance(raw_student_id, int):
                raise ValidationError("Each attendance entry must include a valid student ID.", field="student_id")
            if raw_student_id not in existing_ids:
                raise RecordNotFoundError(f"Student with ID {raw_student_id} was not found.")
            if raw_student_id in seen_students:
                raise ValidationError(
                    f"Duplicate student ID {raw_student_id} in bulk attendance submission.",
                    field="student_id",
                )
            seen_students.add(raw_student_id)

            validated_status = validate_attendance_status(
                str(entry.get("status")) if entry.get("status") is not None else None
            )
            raw_remarks = entry.get("remarks", "")
            cleaned_remarks = str(raw_remarks).strip() if raw_remarks is not None else ""

            validated_records.append(
                AttendanceRecord(
                    student_id=raw_student_id,
                    subject_id=subject_id,
                    attendance_date=validated_date,
                    status=validated_status,
                    remarks=cleaned_remarks,
                )
            )

        return self.attendance_repo.upsert_bulk_attendance(validated_records)

    def update_attendance(
        self,
        record_id: int,
        student_id: int,
        subject_id: int,
        attendance_date: str,
        status: str,
        remarks: str = "",
    ) -> AttendanceRecord:
        """Validate fields and update an existing attendance record by ID."""
        self._require_student(student_id)
        self._require_subject(subject_id)
        validated_date = validate_date(
            attendance_date,
            field_label="Attendance date",
            field_name="attendance_date",
            allow_future=False,
        )
        validated_status = validate_attendance_status(status)
        cleaned_remarks = remarks.strip() if isinstance(remarks, str) else ""

        return self.attendance_repo.update(
            AttendanceRecord(
                id=record_id,
                student_id=student_id,
                subject_id=subject_id,
                attendance_date=validated_date,
                status=validated_status,
                remarks=cleaned_remarks,
            )
        )

    def get_student_attendance(
        self,
        student_id: int,
        subject_id: int | None = None,
    ) -> list[AttendanceRecord]:
        """Retrieve raw attendance records for a student."""
        self._require_student(student_id)
        if subject_id is not None:
            self._require_subject(subject_id)
        return self.attendance_repo.get_by_student(student_id, subject_id)

    def get_attendance_by_date_range(
        self,
        start_date: str,
        end_date: str,
        student_id: int | None = None,
        subject_id: int | None = None,
    ) -> list[AttendanceRecord]:
        """Validate date range and retrieve attendance records."""
        validated_start = validate_date(start_date, "Start date", "start_date", allow_future=True)
        validated_end = validate_date(end_date, "End date", "end_date", allow_future=True)
        if validated_start > validated_end:
            raise ValidationError("Start date cannot be after end date.", field="start_date")
        if student_id is not None:
            self._require_student(student_id)
        if subject_id is not None:
            self._require_subject(subject_id)
        return self.attendance_repo.get_by_date_range(
            validated_start,
            validated_end,
            student_id=student_id,
            subject_id=subject_id,
        )

    def get_student_attendance_summary(
        self,
        student_id: int,
        subject_id: int | None = None,
    ) -> dict[str, object]:
        """Calculate attendance statistics and threshold flags for one student."""
        self._require_student(student_id)
        if subject_id is not None:
            self._require_subject(subject_id)

        raw = self.attendance_repo.get_attendance_summary(
            student_id=student_id,
            subject_id=subject_id,
            late_weight=LATE_ATTENDANCE_WEIGHT,
        )
        total = int(raw["total_classes"])
        percentage = float(raw["percentage"])
        risk_level = self.classify_attendance_risk(percentage, total)

        return {
            **raw,
            "risk_level": risk_level,
            "is_eligible": total == 0 or percentage >= ATTENDANCE_ELIGIBILITY_THRESHOLD,
            "below_eligibility": total > 0 and percentage < ATTENDANCE_ELIGIBILITY_THRESHOLD,
            "below_warning": total > 0 and percentage < ATTENDANCE_WARNING_THRESHOLD,
            "late_weight": LATE_ATTENDANCE_WEIGHT,
        }

    def get_student_subject_wise_attendance(self, student_id: int) -> list[dict[str, object]]:
        """Build a per-subject attendance breakdown for a student."""
        self._require_student(student_id)
        records = self.attendance_repo.get_by_student(student_id)
        if not records:
            return []

        subjects_by_id = {sub.id: sub for sub in self.subject_repo.get_all()}
        grouped_subject_ids = sorted({rec.subject_id for rec in records})

        breakdown: list[dict[str, object]] = []
        for sub_id in grouped_subject_ids:
            subject = subjects_by_id.get(sub_id)
            if subject is None:
                continue
            summary = self.get_student_attendance_summary(student_id, subject_id=sub_id)
            breakdown.append(
                {
                    "subject_id": sub_id,
                    "subject_code": subject.subject_code,
                    "subject_name": subject.subject_name,
                    "semester": subject.semester,
                    **summary,
                }
            )
        breakdown.sort(key=lambda item: (int(item["semester"]), str(item["subject_code"])))
        return breakdown

    def get_subject_attendance_summary(
        self,
        subject_id: int,
        attendance_date: str | None = None,
    ) -> dict[str, object]:
        """Compute attendance counts and rate for a subject (optionally on one date)."""
        subject = self._require_subject(subject_id)
        validated_date = (
            validate_date(attendance_date, "Attendance date", "attendance_date", allow_future=True)
            if attendance_date is not None and attendance_date.strip()
            else None
        )
        records = self.attendance_repo.get_by_subject(subject_id, validated_date)
        total = len(records)
        present_count = sum(1 for r in records if r.status == "Present")
        absent_count = sum(1 for r in records if r.status == "Absent")
        late_count = sum(1 for r in records if r.status == "Late")

        if total == 0:
            percentage = 0.0
        else:
            effective_present = present_count + (late_count * LATE_ATTENDANCE_WEIGHT)
            percentage = round((effective_present / total) * 100.0, 2)

        return {
            "subject_id": subject.id,
            "subject_code": subject.subject_code,
            "subject_name": subject.subject_name,
            "semester": subject.semester,
            "attendance_date": validated_date,
            "total_records": total,
            "present_count": present_count,
            "absent_count": absent_count,
            "late_count": late_count,
            "percentage": percentage,
            "records": records,
        }

    def get_students_below_threshold(
        self,
        threshold: float = ATTENDANCE_ELIGIBILITY_THRESHOLD,
    ) -> list[dict[str, object]]:
        """Return students with recorded attendance strictly below `threshold`."""
        flagged: list[dict[str, object]] = []
        for student in self.student_repo.get_all():
            summary = self.get_student_attendance_summary(student.id)
            total = int(summary["total_classes"])
            percentage = float(summary["percentage"])
            if total > 0 and percentage < threshold:
                flagged.append(
                    {
                        "student": student,
                        "total_classes": total,
                        "present_count": summary["present_count"],
                        "absent_count": summary["absent_count"],
                        "late_count": summary["late_count"],
                        "percentage": percentage,
                        "risk_level": summary["risk_level"],
                    }
                )
        flagged.sort(key=lambda item: float(item["percentage"]))
        return flagged
