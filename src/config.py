"""Central configuration for the Student Management System.

All application paths, academic domain options, configurable grading scales,
GPA/CGPA assumptions, attendance/academic risk thresholds, initial B.Tech
AI & Data Science seed subjects, and UI styling tokens live here so changes
can be made in one place without modifying business logic or SQL queries.
"""

from dataclasses import dataclass
from pathlib import Path


# ---------------------------------------------------------------------------
# Filesystem Paths
# ---------------------------------------------------------------------------
BASE_DIR: Path = Path(__file__).resolve().parent.parent
DATA_DIR: Path = BASE_DIR / "data"
EXPORTS_DIR: Path = DATA_DIR / "exports"
DB_PATH: Path = DATA_DIR / "student_management.db"
LOGS_DIR: Path = BASE_DIR / "logs"
LOG_FILE_PATH: Path = LOGS_DIR / "app.log"


# ---------------------------------------------------------------------------
# Application Metadata & Window Settings
# ---------------------------------------------------------------------------
APP_TITLE: str = "Student Management System"
APP_SUBTITLE: str = "B.Tech AI & Data Science Academic Portal"
APP_VERSION: str = "1.0.0"
WINDOW_GEOMETRY: str = "1240x760"
MIN_WINDOW_WIDTH: int = 1040
MIN_WINDOW_HEIGHT: int = 660


# ---------------------------------------------------------------------------
# Academic Domain Options
# ---------------------------------------------------------------------------
DEPARTMENTS: tuple[str, ...] = (
    "AI & Data Science",
    "Computer Science & Engineering",
    "Information Technology",
    "Electronics & Communication",
)

SEMESTERS: tuple[int, ...] = tuple(range(1, 9))
GENDERS: tuple[str, ...] = ("Male", "Female", "Other")
ATTENDANCE_STATUSES: tuple[str, ...] = ("Present", "Absent", "Late")
EXAM_TYPES: tuple[str, ...] = (
    "Internal 1",
    "Internal 2",
    "Lab",
    "End Semester",
)


# ---------------------------------------------------------------------------
# Configurable Grading Scale & GPA/CGPA Assumptions
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class GradeBand:
    """Represents one percentage tier in the configurable grading scale."""

    min_percentage: float
    letter_grade: str
    grade_points: float
    remark: str


# Ordered strictly from highest min_percentage to lowest.
# Evaluators check bands from top to bottom and pick the first match where
# `percentage >= band.min_percentage`.
GRADING_SCALE: tuple[GradeBand, ...] = (
    GradeBand(min_percentage=90.0, letter_grade="O", grade_points=10.0, remark="Outstanding"),
    GradeBand(min_percentage=80.0, letter_grade="A+", grade_points=9.0, remark="Excellent"),
    GradeBand(min_percentage=70.0, letter_grade="A", grade_points=8.0, remark="Very Good"),
    GradeBand(min_percentage=60.0, letter_grade="B+", grade_points=7.0, remark="Good"),
    GradeBand(min_percentage=50.0, letter_grade="B", grade_points=6.0, remark="Above Average"),
    GradeBand(min_percentage=40.0, letter_grade="C", grade_points=5.0, remark="Pass"),
    GradeBand(min_percentage=0.0, letter_grade="F", grade_points=0.0, remark="Fail"),
)

GPA_SCALE_MAX: float = 10.0
PASSING_PERCENTAGE: float = 40.0

# GPA / CGPA Calculation Assumptions (referenced by marks_service & README):
# 1. Subject Percentage:
#    For each subject with at least one recorded exam,
#    `subject_pct = (sum(marks_obtained) / sum(max_marks)) * 100`.
# 2. Subject Grade Points:
#    `subject_pct` is matched against `GRADING_SCALE` to obtain `grade_points` (0-10).
# 3. Credit-Weighted GPA:
#    `GPA = sum(subject_grade_points * subject_credits) / sum(attempted_credits)`.
#    - SGPA uses only subjects belonging to the selected semester that have marks.
#    - CGPA uses all subjects across all semesters that have at least one mark entry.
# 4. Unassessed Subjects:
#    Subjects with no marks recorded yet are excluded from the denominator so
#    students are not penalized before exams occur.


# ---------------------------------------------------------------------------
# Configurable Attendance & Academic Risk Thresholds
# ---------------------------------------------------------------------------
ATTENDANCE_ELIGIBILITY_THRESHOLD: float = 75.0  # Minimum % required for exam eligibility
ATTENDANCE_WARNING_THRESHOLD: float = 80.0      # Caution band between 75% and 80%
LATE_ATTENDANCE_WEIGHT: float = 1.0             # Weight of 'Late' (1.0 = full, 0.5 = half)

ACADEMIC_CRITICAL_THRESHOLD: float = 40.0       # Below passing % -> High Academic Risk
ACADEMIC_WARNING_THRESHOLD: float = 50.0        # Between 40% and 50% -> Moderate Risk


# ---------------------------------------------------------------------------
# Seed Data: Default B.Tech AI & Data Science Subjects (First Launch Only)
# Note: Only reference subjects are seeded; no fake student records are created.
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class SeedSubject:
    """Initial curriculum subject inserted if the subjects table is empty."""

    subject_code: str
    subject_name: str
    semester: int
    credits: int


DEFAULT_SUBJECTS: tuple[SeedSubject, ...] = (
    SeedSubject("AI101", "Python Programming", semester=1, credits=4),
    SeedSubject("AI201", "Data Structures", semester=2, credits=4),
    SeedSubject("AI202", "Probability and Statistics", semester=2, credits=4),
    SeedSubject("AI301", "Database Management Systems", semester=3, credits=4),
    SeedSubject("AI401", "Artificial Intelligence", semester=4, credits=4),
    SeedSubject("AI501", "Data Mining", semester=5, credits=3),
    SeedSubject("AI502", "Machine Learning", semester=5, credits=4),
    SeedSubject("AI601", "Deep Learning", semester=6, credits=4),
)


# ---------------------------------------------------------------------------
# UI Theme Palette & Typography
# ---------------------------------------------------------------------------
COLORS: dict[str, str] = {
    "bg_main": "#F4F6F9",
    "bg_card": "#FFFFFF",
    "bg_sidebar": "#0F172A",
    "bg_sidebar_hover": "#1E293B",
    "bg_sidebar_active": "#2563EB",
    "text_primary": "#0F172A",
    "text_secondary": "#475569",
    "text_muted": "#64748B",
    "text_on_dark": "#F8FAFC",
    "accent": "#2563EB",
    "accent_hover": "#1D4ED8",
    "success": "#16A34A",
    "warning": "#D97706",
    "danger": "#DC2626",
    "border": "#E2E8F0",
    "row_even": "#FFFFFF",
    "row_odd": "#F8FAFC",
}

FONTS: dict[str, tuple[str, int] | tuple[str, int, str]] = {
    "title": ("Segoe UI", 18, "bold"),
    "heading": ("Segoe UI", 13, "bold"),
    "subheading": ("Segoe UI", 11, "bold"),
    "body": ("Segoe UI", 10),
    "body_bold": ("Segoe UI", 10, "bold"),
    "small": ("Segoe UI", 9),
    "kpi": ("Segoe UI", 22, "bold"),
}
