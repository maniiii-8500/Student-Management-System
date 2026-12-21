"""Business logic service for marks, grading, GPA/CGPA, and academic risk."""

from pathlib import Path

from src.config import (
    ACADEMIC_CRITICAL_THRESHOLD,
    ACADEMIC_WARNING_THRESHOLD,
    DB_PATH,
    GRADING_SCALE,
    GradeBand,
    PASSING_PERCENTAGE,
)
from src.models.entities import MarkRecord, Student, Subject
from src.repositories.marks_repository import MarksRepository
from src.repositories.student_repository import StudentRepository
from src.repositories.subject_repository import SubjectRepository
from src.utils.exceptions import RecordNotFoundError
from src.utils.validators import validate_exam_type, validate_marks, validate_semester


class AcademicService:
    """Manages exam marks, grading scale mapping, SGPA/CGPA, and academic risk."""

    def __init__(
        self,
        db_path: Path | str = DB_PATH,
        marks_repo: MarksRepository | None = None,
        student_repo: StudentRepository | None = None,
        subject_repo: SubjectRepository | None = None,
    ) -> None:
        self.marks_repo = marks_repo or MarksRepository(db_path)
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

    def get_compatible_subjects(self, student_id: int) -> list[Subject]:
        """Return subjects up to the student's current semester (semester <= student.semester)."""
        student = self._require_student(student_id)
        return [
            subject
            for subject in self.subject_repo.get_all()
            if subject.semester <= student.semester
        ]

    @staticmethod
    def resolve_grade_band(percentage: float) -> GradeBand:
        """Map a percentage score to its configured GradeBand (top-down match)."""
        for band in GRADING_SCALE:
            if percentage >= band.min_percentage:
                return band
        return GRADING_SCALE[-1]

    @staticmethod
    def classify_academic_risk(overall_percentage: float, subject_count: int) -> str:
        """Classify academic standing using configured risk thresholds."""
        if subject_count == 0:
            return "No Data"
        if overall_percentage < ACADEMIC_CRITICAL_THRESHOLD:
            return "Critical"
        if overall_percentage < ACADEMIC_WARNING_THRESHOLD:
            return "Warning"
        return "Good"

    def record_marks(
        self,
        student_id: int,
        subject_id: int,
        exam_type: str,
        marks_obtained: float | int | str,
        max_marks: float | int | str,
    ) -> MarkRecord:
        """Validate student, subject, exam type, and scores, then save marks."""
        self._require_student(student_id)
        self._require_subject(subject_id)
        validated_exam = validate_exam_type(exam_type)
        obtained, maximum = validate_marks(marks_obtained, max_marks)

        return self.marks_repo.record_marks(
            MarkRecord(
                student_id=student_id,
                subject_id=subject_id,
                exam_type=validated_exam,
                marks_obtained=obtained,
                max_marks=maximum,
            )
        )

    def update_marks(
        self,
        mark_id: int,
        student_id: int,
        subject_id: int,
        exam_type: str,
        marks_obtained: float | int | str,
        max_marks: float | int | str,
    ) -> MarkRecord:
        """Validate inputs and update an existing mark entry by ID."""
        self._require_student(student_id)
        self._require_subject(subject_id)
        validated_exam = validate_exam_type(exam_type)
        obtained, maximum = validate_marks(marks_obtained, max_marks)

        return self.marks_repo.update(
            MarkRecord(
                id=mark_id,
                student_id=student_id,
                subject_id=subject_id,
                exam_type=validated_exam,
                marks_obtained=obtained,
                max_marks=maximum,
            )
        )

    def delete_marks(self, mark_id: int) -> bool:
        """Delete a mark record by ID."""
        deleted = self.marks_repo.delete(mark_id)
        if not deleted:
            raise RecordNotFoundError(f"Mark record with ID {mark_id} was not found.")
        return True

    def get_student_marks(
        self,
        student_id: int,
        subject_id: int | None = None,
    ) -> list[MarkRecord]:
        """Retrieve all raw mark entries for a student."""
        self._require_student(student_id)
        if subject_id is not None:
            self._require_subject(subject_id)
        return self.marks_repo.get_by_student(student_id, subject_id)

    def get_subject_marks(
        self,
        subject_id: int,
        exam_type: str | None = None,
    ) -> list[MarkRecord]:
        """Retrieve all raw mark entries for a subject."""
        self._require_subject(subject_id)
        validated_exam = (
            validate_exam_type(exam_type)
            if exam_type is not None and exam_type.strip()
            else None
        )
        return self.marks_repo.get_by_subject(subject_id, validated_exam)

    def get_subject_wise_performance(
        self,
        student_id: int,
        semester: int | None = None,
    ) -> list[dict[str, object]]:
        """Compute subject-wise percentages, letter grades, and grade points for a student."""
        self._require_student(student_id)
        validated_sem = validate_semester(semester) if semester is not None else None

        rows = self.marks_repo.get_subject_wise_percentages(student_id)
        if validated_sem is not None:
            rows = [row for row in rows if int(row["semester"]) == validated_sem]

        enriched: list[dict[str, object]] = []
        for row in rows:
            pct = float(row["percentage"])
            band = self.resolve_grade_band(pct)
            enriched.append(
                {
                    **row,
                    "letter_grade": band.letter_grade,
                    "grade_points": band.grade_points,
                    "remark": band.remark,
                    "passed": pct >= PASSING_PERCENTAGE,
                }
            )
        return enriched

    @staticmethod
    def _compute_credit_weighted_gpa(subject_summaries: list[dict[str, object]]) -> float:
        """Calculate credit-weighted GPA from graded subject summaries."""
        total_credits = sum(int(item["credits"]) for item in subject_summaries)
        if total_credits <= 0:
            return 0.0
        weighted_points = sum(
            float(item["grade_points"]) * int(item["credits"])
            for item in subject_summaries
        )
        return round(weighted_points / total_credits, 2)

    def calculate_semester_gpa(self, student_id: int, semester: int) -> float:
        """Compute SGPA for a specific semester using configured grading & credit rules."""
        validated_sem = validate_semester(semester)
        subject_summaries = self.get_subject_wise_performance(student_id, semester=validated_sem)
        return self._compute_credit_weighted_gpa(subject_summaries)

    def calculate_cgpa(self, student_id: int) -> float:
        """Compute cumulative GPA across all assessed subjects for a student."""
        subject_summaries = self.get_subject_wise_performance(student_id)
        return self._compute_credit_weighted_gpa(subject_summaries)

    def get_student_academic_summary(self, student_id: int) -> dict[str, object]:
        """Compute full academic performance summary (SGPA, CGPA, grade, risk) for a student."""
        student = self._require_student(student_id)
        subject_summaries = self.get_subject_wise_performance(student_id)

        total_obtained = round(sum(float(item["total_obtained"]) for item in subject_summaries), 2)
        total_max = round(sum(float(item["total_max"]) for item in subject_summaries), 2)
        overall_percentage = (
            round((total_obtained / total_max) * 100.0, 2) if total_max > 0 else 0.0
        )

        overall_band = (
            self.resolve_grade_band(overall_percentage) if subject_summaries else None
        )
        cgpa = self._compute_credit_weighted_gpa(subject_summaries)
        current_sem_subjects = [
            item for item in subject_summaries if int(item["semester"]) == student.semester
        ]
        current_sgpa = self._compute_credit_weighted_gpa(current_sem_subjects)
        attempted_credits = sum(int(item["credits"]) for item in subject_summaries)
        failed_subjects = [item for item in subject_summaries if not bool(item["passed"])]
        risk_level = self.classify_academic_risk(overall_percentage, len(subject_summaries))

        return {
            "subject_count": len(subject_summaries),
            "attempted_credits": attempted_credits,
            "total_obtained": total_obtained,
            "total_max": total_max,
            "overall_percentage": overall_percentage,
            "overall_grade": overall_band.letter_grade if overall_band else "N/A",
            "overall_remark": overall_band.remark if overall_band else "No Marks Recorded",
            "sgpa": current_sgpa,
            "cgpa": cgpa,
            "failed_subjects": failed_subjects,
            "failed_subject_count": len(failed_subjects),
            "risk_level": risk_level,
            "at_risk": len(subject_summaries) > 0 and overall_percentage < ACADEMIC_WARNING_THRESHOLD,
            "subject_summaries": subject_summaries,
        }

    def get_students_at_academic_risk(
        self,
        threshold: float = ACADEMIC_WARNING_THRESHOLD,
    ) -> list[dict[str, object]]:
        """Identify assessed students whose overall percentage is below `threshold`."""
        flagged: list[dict[str, object]] = []
        for student in self.student_repo.get_all():
            summary = self.get_student_academic_summary(student.id)
            subject_count = int(summary["subject_count"])
            overall_pct = float(summary["overall_percentage"])
            if subject_count > 0 and overall_pct < threshold:
                flagged.append(
                    {
                        "student": student,
                        "overall_percentage": overall_pct,
                        "cgpa": summary["cgpa"],
                        "overall_grade": summary["overall_grade"],
                        "failed_subject_count": summary["failed_subject_count"],
                        "risk_level": summary["risk_level"],
                    }
                )
        flagged.sort(key=lambda item: float(item["overall_percentage"]))
        return flagged
