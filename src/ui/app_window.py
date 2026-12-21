"""Main application shell coordinating navigation, layout, and lifecycle."""

from dataclasses import dataclass
from pathlib import Path
import tkinter as tk

from src.config import (
    APP_SUBTITLE,
    APP_TITLE,
    COLORS,
    DB_PATH,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    WINDOW_GEOMETRY,
)
from src.services.academic_service import AcademicService
from src.services.analytics_service import AnalyticsService
from src.services.attendance_service import AttendanceService
from src.services.export_service import ExportService
from src.services.student_service import StudentService
from src.ui.theme import SPACING, configure_theme
from src.ui.views.attendance_view import AttendanceView
from src.ui.views.dashboard_view import DashboardView
from src.ui.views.marks_view import MarksView
from src.ui.views.reports_view import ReportsView
from src.ui.views.students_view import StudentsView
from src.ui.widgets.header import HeaderBar
from src.ui.widgets.sidebar import Sidebar
from src.utils.logger import setup_logger

logger = setup_logger("sms.ui.app")


@dataclass(frozen=True)
class NavPageConfig:
    """Metadata for a single sidebar navigation route."""

    key: str
    nav_label: str
    header_title: str
    header_subtitle: str
    placeholder_description: str = ""


NAV_PAGES: tuple[NavPageConfig, ...] = (
    NavPageConfig(
        key="dashboard",
        nav_label="Dashboard",
        header_title="Academic Dashboard",
        header_subtitle="Overview of student enrollment, attendance, CGPA, and risk indicators",
    ),
    NavPageConfig(
        key="students",
        nav_label="Students",
        header_title="Student Management",
        header_subtitle="Registration, directory search, filtering, updates, and deletion",
        placeholder_description=(
            "The Student Management module (registration, directory table, search, "
            "filtering, update, and safe deletion with cascade warning) will be "
            "implemented in Phase 6."
        ),
    ),
    NavPageConfig(
        key="attendance",
        nav_label="Attendance",
        header_title="Attendance Management",
        header_subtitle="Daily subject attendance marking and eligibility monitoring",
        placeholder_description=(
            "The Attendance Management module (daily class marking, bulk submission, "
            "and student attendance logs) will be implemented in Phase 6."
        ),
    ),
    NavPageConfig(
        key="marks",
        nav_label="Marks",
        header_title="Academic Marks",
        header_subtitle="Subject-wise assessment scores, updates, and grading",
        placeholder_description=(
            "The Academic Marks module (exam mark entry, score validation, updates, "
            "and subject mark sheets) will be implemented in Phase 6."
        ),
    ),
    NavPageConfig(
        key="reports",
        nav_label="Reports",
        header_title="Performance Reports",
        header_subtitle="Student transcripts, risk flags, and CSV report exports",
        placeholder_description=(
            "The Performance Reports module (student report cards, SGPA/CGPA breakdown, "
            "risk alerts, and CSV export) will be implemented in Phase 6."
        ),
    ),
)


class AppWindow:
    """Main Tkinter desktop window with sidebar navigation and swappable views."""

    def __init__(self, root: tk.Tk, db_path: Path | str = DB_PATH) -> None:
        self.root = root
        self.db_path = db_path
        self.analytics_service = AnalyticsService(db_path)
        self.student_service = StudentService(db_path)
        self.attendance_service = AttendanceService(db_path)
        self.academic_service = AcademicService(db_path)
        self.export_service = ExportService(db_path)

        self._pages_by_key = {page.key: page for page in NAV_PAGES}
        self._views: dict[str, tk.Frame] = {}
        self._current_key: str | None = None
        self._is_shut_down = False

        self._configure_root()
        configure_theme(self.root)
        self._build_shell()
        self.navigate_to("dashboard")

    def _configure_root(self) -> None:
        self.root.title(f"{APP_TITLE} - {APP_SUBTITLE}")
        self.root.geometry(WINDOW_GEOMETRY)
        self.root.minsize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.root.configure(bg=COLORS["bg_main"])
        self.root.protocol("WM_DELETE_WINDOW", self.shutdown)

    def _build_shell(self) -> None:
        container = tk.Frame(self.root, bg=COLORS["bg_main"])
        container.pack(fill="both", expand=True)

        self.sidebar = Sidebar(
            container,
            items=[(page.key, page.nav_label) for page in NAV_PAGES],
            on_select=self.navigate_to,
        )
        self.sidebar.pack(side="left", fill="y")

        workspace = tk.Frame(container, bg=COLORS["bg_main"])
        workspace.pack(side="right", fill="both", expand=True)

        self.header = HeaderBar(workspace, on_refresh=self.refresh_current_view)
        self.header.pack(side="top", fill="x")

        self.content_area = tk.Frame(workspace, bg=COLORS["bg_main"])
        self.content_area.pack(
            side="top",
            fill="both",
            expand=True,
            padx=SPACING["lg"],
            pady=SPACING["lg"],
        )

    def _get_or_create_view(self, key: str) -> tk.Frame:
        if key in self._views:
            return self._views[key]

        page = self._pages_by_key[key]
        if key == "dashboard":
            view: tk.Frame = DashboardView(
                self.content_area,
                analytics_service=self.analytics_service,
            )
        elif key == "students":
            view = StudentsView(
                self.content_area,
                student_service=self.student_service,
            )
        elif key == "attendance":
            view = AttendanceView(
                self.content_area,
                attendance_service=self.attendance_service,
                student_service=self.student_service,
            )
        elif key == "marks":
            view = MarksView(
                self.content_area,
                academic_service=self.academic_service,
                student_service=self.student_service,
            )
        else:
            view = ReportsView(
                self.content_area,
                analytics_service=self.analytics_service,
                student_service=self.student_service,
                export_service=self.export_service,
            )

        self._views[key] = view
        return view

    def navigate_to(self, key: str) -> None:
        """Switch the visible workspace view and update sidebar/header state."""
        if key not in self._pages_by_key:
            logger.warning("Attempted navigation to unknown page key: %s", key)
            return

        if self._current_key and self._current_key in self._views:
            self._views[self._current_key].pack_forget()

        page = self._pages_by_key[key]
        view = self._get_or_create_view(key)
        view.pack(fill="both", expand=True)

        if hasattr(view, "refresh"):
            view.refresh()

        self.sidebar.set_active(key)
        self.header.set_header(page.header_title, page.header_subtitle)
        self._current_key = key

    def refresh_current_view(self) -> None:
        """Refresh the active view when the header Refresh button is clicked."""
        if self._current_key and self._current_key in self._views:
            view = self._views[self._current_key]
            if hasattr(view, "refresh"):
                view.refresh()

    @property
    def current_page_key(self) -> str | None:
        """Return the currently active navigation route key."""
        return self._current_key

    def shutdown(self) -> None:
        """Gracefully close the application window."""
        if self._is_shut_down:
            return
        self._is_shut_down = True
        logger.info("Shutting down Student Management System UI.")
        try:
            self.root.destroy()
        except tk.TclError:
            pass
