"""Dashboard overview screen displaying live academic and attendance KPIs."""

import tkinter as tk
from tkinter import messagebox, ttk

from src.config import COLORS, FONTS
from src.services.analytics_service import AnalyticsService
from src.ui.theme import DIMENSIONS, SPACING
from src.ui.widgets.data_table import DataTable, TableColumn
from src.ui.widgets.stat_card import StatCard
from src.utils.exceptions import AppError
from src.utils.logger import setup_logger

logger = setup_logger("sms.ui.dashboard")


class DashboardView(tk.Frame):
    """Academic overview dashboard powered by AnalyticsService."""

    def __init__(
        self,
        parent: tk.Misc,
        analytics_service: AnalyticsService,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg_main"])
        self._analytics_service = analytics_service

        self._build_layout()
        self.refresh()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(2, weight=1)

        # Optional empty-state banner (row 0, shown only when 0 students exist)
        self._empty_banner = tk.Frame(
            self,
            bg="#EFF6FF",
            highlightbackground="#BFDBFE",
            highlightthickness=1,
        )
        self._empty_banner_label = tk.Label(
            self._empty_banner,
            text="",
            bg="#EFF6FF",
            fg="#1E3A8A",
            font=FONTS["body"],
            anchor="w",
            justify="left",
            padx=DIMENSIONS["card_pad_x"],
            pady=SPACING["sm"],
        )
        self._empty_banner_label.pack(fill="x")

        # Row 1: KPI Stat Cards
        kpi_row = tk.Frame(self, bg=COLORS["bg_main"])
        kpi_row.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["lg"]))
        for col_idx in range(4):
            kpi_row.grid_columnconfigure(col_idx, weight=1, uniform="kpi_cards")

        self._card_students = StatCard(
            kpi_row,
            title="TOTAL STUDENTS",
            value="0",
            subtitle="0 curriculum subjects",
            accent_color=COLORS["accent"],
        )
        self._card_attendance = StatCard(
            kpi_row,
            title="AVG ATTENDANCE",
            value="N/A",
            subtitle="0 students tracked",
            accent_color=COLORS["success"],
        )
        self._card_cgpa = StatCard(
            kpi_row,
            title="AVG CGPA (10-PT)",
            value="N/A",
            subtitle="0 students assessed",
            accent_color=COLORS["accent"],
        )
        self._card_risk = StatCard(
            kpi_row,
            title="AT-RISK STUDENTS",
            value="0",
            subtitle="0 attendance | 0 academic",
            accent_color=COLORS["warning"],
        )

        self._card_students.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["sm"]))
        self._card_attendance.grid(row=0, column=1, sticky="nsew", padx=SPACING["sm"])
        self._card_cgpa.grid(row=0, column=2, sticky="nsew", padx=SPACING["sm"])
        self._card_risk.grid(row=0, column=3, sticky="nsew", padx=(SPACING["sm"], 0))

        # Row 2: Summaries Grid (Department summary | Semester & Top Performers)
        content_grid = tk.Frame(self, bg=COLORS["bg_main"])
        content_grid.grid(row=2, column=0, sticky="nsew")
        content_grid.grid_columnconfigure(0, weight=3)
        content_grid.grid_columnconfigure(1, weight=2)
        content_grid.grid_rowconfigure(0, weight=1)

        # Left Panel: Department Summary
        dept_panel = self._create_section_panel(
            content_grid,
            "Department Summary",
            "Attendance, marks, and risk counts grouped by department",
        )
        dept_panel.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["md"]))

        self._dept_table = DataTable(
            dept_panel,
            columns=(
                TableColumn("department", "Department", width=180, anchor="w"),
                TableColumn("student_count", "Students", width=80, anchor="center"),
                TableColumn("average_attendance", "Avg Att %", width=90, anchor="center"),
                TableColumn("average_percentage", "Avg Marks %", width=100, anchor="center"),
                TableColumn("average_cgpa", "Avg CGPA", width=85, anchor="center"),
                TableColumn("at_risk_count", "At Risk", width=75, anchor="center"),
            ),
            height=10,
            empty_message="No department statistics yet.",
        )
        self._dept_table.pack(fill="both", expand=True, pady=(SPACING["sm"], 0))

        # Right Column: Semester Summary + Top Performers
        right_col = tk.Frame(content_grid, bg=COLORS["bg_main"])
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_rowconfigure(0, weight=1)
        right_col.grid_rowconfigure(1, weight=1)

        sem_panel = self._create_section_panel(
            right_col,
            "Semester Overview",
            "Active student cohorts by semester",
        )
        sem_panel.grid(row=0, column=0, sticky="nsew", pady=(0, SPACING["md"]))

        self._sem_table = DataTable(
            sem_panel,
            columns=(
                TableColumn("semester", "Sem", width=65, anchor="center"),
                TableColumn("student_count", "Students", width=80, anchor="center"),
                TableColumn("average_attendance", "Avg Att %", width=90, anchor="center"),
                TableColumn("average_cgpa", "Avg CGPA", width=85, anchor="center"),
            ),
            height=5,
            empty_message="No semester statistics yet.",
        )
        self._sem_table.pack(fill="both", expand=True, pady=(SPACING["sm"], 0))

        top_panel = self._create_section_panel(
            right_col,
            "Top Performers",
            "Ranked by cumulative CGPA",
        )
        top_panel.grid(row=1, column=0, sticky="nsew")

        self._top_table = DataTable(
            top_panel,
            columns=(
                TableColumn("rank", "Rank", width=55, anchor="center"),
                TableColumn("roll_number", "Roll No", width=95, anchor="w"),
                TableColumn("full_name", "Student", width=130, anchor="w"),
                TableColumn("cgpa", "CGPA", width=70, anchor="center"),
                TableColumn("overall_grade", "Grade", width=65, anchor="center"),
            ),
            height=5,
            empty_message="No assessed students yet.",
        )
        self._top_table.pack(fill="both", expand=True, pady=(SPACING["sm"], 0))

    @staticmethod
    def _create_section_panel(parent: tk.Misc, title: str, subtitle: str) -> tk.Frame:
        panel = tk.Frame(
            parent,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=DIMENSIONS["card_pad_x"],
            pady=DIMENSIONS["card_pad_y"],
        )
        ttk.Label(panel, text=title, style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(panel, text=subtitle, style="CardMuted.TLabel").pack(anchor="w")
        return panel

    def refresh(self) -> None:
        """Reload dashboard metrics and tables from AnalyticsService."""
        try:
            stats = self._analytics_service.get_overall_statistics()
            dept_rows = self._analytics_service.get_department_summary()
            sem_rows = self._analytics_service.get_semester_summary()
            top_students = self._analytics_service.get_top_performing_students(limit=5)
        except AppError as exc:
            logger.exception("Failed to load dashboard statistics: %s", exc)
            messagebox.showerror("Dashboard Error", str(exc))
            return

        total_students = int(stats["total_students"])
        total_subjects = int(stats["total_subjects"])
        att_tracked = int(stats["students_with_attendance"])
        marks_tracked = int(stats["students_with_marks"])

        if total_students == 0:
            self._empty_banner_label.configure(
                text=(
                    f"Database initialized with {total_subjects} B.Tech AI & Data Science subjects. "
                    "No students are registered yet; summary tables will populate once records are added."
                )
            )
            self._empty_banner.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["md"]))
        else:
            self._empty_banner.grid_forget()

        self._card_students.set_value(
            str(total_students),
            subtitle=f"{total_subjects} curriculum subjects",
        )

        if att_tracked > 0:
            avg_att = float(stats["average_attendance_percentage"])
            att_color = COLORS["success"] if avg_att >= 75.0 else COLORS["danger"]
            self._card_attendance.set_value(
                f"{avg_att:.1f}%",
                subtitle=f"{att_tracked} student(s) tracked",
                accent_color=att_color,
            )
        else:
            self._card_attendance.set_value(
                "N/A",
                subtitle="0 students tracked",
                accent_color=COLORS["text_muted"],
            )

        if marks_tracked > 0:
            avg_cgpa = float(stats["average_cgpa"])
            avg_pct = float(stats["average_academic_percentage"])
            self._card_cgpa.set_value(
                f"{avg_cgpa:.2f}",
                subtitle=f"Avg {avg_pct:.1f}% across {marks_tracked} student(s)",
                accent_color=COLORS["accent"],
            )
        else:
            self._card_cgpa.set_value(
                "N/A",
                subtitle="0 students assessed",
                accent_color=COLORS["text_muted"],
            )

        total_risk = int(stats["total_at_risk_students"])
        att_risk = int(stats["attendance_risk_count"])
        acad_risk = int(stats["academic_risk_count"])
        risk_color = COLORS["danger"] if total_risk > 0 else COLORS["success"]
        self._card_risk.set_value(
            str(total_risk),
            subtitle=f"{att_risk} attendance | {acad_risk} academic",
            accent_color=risk_color,
        )

        self._dept_table.set_rows(
            [
                {
                    "department": item["department"],
                    "student_count": item["student_count"],
                    "average_attendance": f"{float(item['average_attendance']):.1f}%",
                    "average_percentage": f"{float(item['average_percentage']):.1f}%",
                    "average_cgpa": f"{float(item['average_cgpa']):.2f}",
                    "at_risk_count": item["at_risk_count"],
                }
                for item in dept_rows
            ]
        )

        self._sem_table.set_rows(
            [
                {
                    "semester": f"Sem {item['semester']}",
                    "student_count": item["student_count"],
                    "average_attendance": f"{float(item['average_attendance']):.1f}%",
                    "average_cgpa": f"{float(item['average_cgpa']):.2f}",
                }
                for item in sem_rows
            ]
        )

        self._top_table.set_rows(
            [
                {
                    "rank": item["rank"],
                    "roll_number": item["student"].roll_number,
                    "full_name": item["student"].full_name,
                    "cgpa": f"{float(item['cgpa']):.2f}",
                    "overall_grade": item["overall_grade"],
                }
                for item in top_students
            ]
        )
