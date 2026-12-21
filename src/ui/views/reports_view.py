"""Reports & Analytics view: institutional stats, rankings, risk, transcripts, and CSV exports."""

from collections.abc import Callable
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from src.config import COLORS, EXPORTS_DIR, FONTS
from src.models.entities import Student
from src.services.analytics_service import AnalyticsService
from src.services.export_service import ExportService
from src.services.student_service import StudentService
from src.ui.theme import DIMENSIONS, SPACING
from src.ui.widgets.data_table import DataTable, TableColumn
from src.ui.widgets.form_controls import StyledButton
from src.ui.widgets.stat_card import StatCard
from src.utils.exceptions import AppError
from src.utils.logger import setup_logger

logger = setup_logger("sms.ui.reports")


class ReportsView(tk.Frame):
    """Comprehensive institutional analytics, individual student reports, and CSV export hub."""

    def __init__(
        self,
        parent: tk.Misc,
        analytics_service: AnalyticsService,
        student_service: StudentService,
        export_service: ExportService,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg_main"])
        self._analytics_service = analytics_service
        self._student_service = student_service
        self._export_service = export_service

        self._students: list[Student] = []
        self._student_by_label: dict[str, Student] = {}

        self._top_limit_var = tk.StringVar(value="5")
        self._selected_student_var = tk.StringVar()
        self._student_profile_var = tk.StringVar(value="No students registered yet.")
        self._export_status_var = tk.StringVar(value="Ready to export reports to CSV.")

        self._build_layout()
        self.refresh()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._notebook = ttk.Notebook(self)
        self._notebook.grid(row=0, column=0, sticky="nsew")

        self._overview_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])
        self._rankings_risk_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])
        self._student_export_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])

        self._notebook.add(self._overview_tab, text="  Institutional Overview  ")
        self._notebook.add(self._rankings_risk_tab, text="  Top Performers & Risk Reports  ")
        self._notebook.add(self._student_export_tab, text="  Student Report & CSV Export  ")

        self._build_overview_tab()
        self._build_rankings_risk_tab()
        self._build_student_export_tab()

    # ------------------------------------------------------------------
    # Tab 1: Institutional Overview + Department & Semester Summaries
    # ------------------------------------------------------------------
    def _build_overview_tab(self) -> None:
        self._overview_tab.grid_columnconfigure(0, weight=1)
        self._overview_tab.grid_rowconfigure(1, weight=1)

        kpi_row = tk.Frame(self._overview_tab, bg=COLORS["bg_main"])
        kpi_row.grid(row=0, column=0, sticky="ew", pady=(SPACING["sm"], SPACING["md"]))
        for idx in range(4):
            kpi_row.grid_columnconfigure(idx, weight=1, uniform="report_kpi")

        self._kpi_total_students = StatCard(kpi_row, "TOTAL STUDENTS", "0", "0 subjects")
        self._kpi_avg_attendance = StatCard(kpi_row, "AVG ATTENDANCE", "N/A", "0 tracked", COLORS["success"])
        self._kpi_avg_academic = StatCard(kpi_row, "AVG SCORE & CGPA", "N/A", "Avg CGPA: N/A")
        self._kpi_risk_counts = StatCard(kpi_row, "RISK ALERTS", "0", "0 attendance | 0 academic", COLORS["warning"])

        self._kpi_total_students.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["sm"]))
        self._kpi_avg_attendance.grid(row=0, column=1, sticky="nsew", padx=SPACING["sm"])
        self._kpi_avg_academic.grid(row=0, column=2, sticky="nsew", padx=SPACING["sm"])
        self._kpi_risk_counts.grid(row=0, column=3, sticky="nsew", padx=(SPACING["sm"], 0))

        summaries_grid = tk.Frame(self._overview_tab, bg=COLORS["bg_main"])
        summaries_grid.grid(row=1, column=0, sticky="nsew")
        summaries_grid.grid_columnconfigure(0, weight=1)
        summaries_grid.grid_columnconfigure(1, weight=1)
        summaries_grid.grid_rowconfigure(0, weight=1)

        dept_card = self._create_card(summaries_grid)
        dept_card.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["md"]))
        dept_card.grid_rowconfigure(1, weight=1)
        dept_card.grid_columnconfigure(0, weight=1)

        ttk.Label(dept_card, text="Department-Wise Summary", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, SPACING["sm"])
        )
        self.dept_table = DataTable(
            dept_card,
            columns=(
                TableColumn("department", "Department", width=165, anchor="w"),
                TableColumn("student_count", "Students", width=70, anchor="center"),
                TableColumn("average_attendance", "Avg Att %", width=80, anchor="center"),
                TableColumn("average_percentage", "Avg Score %", width=85, anchor="center"),
                TableColumn("average_cgpa", "Avg CGPA", width=80, anchor="center"),
                TableColumn("at_risk_count", "At Risk", width=65, anchor="center"),
            ),
            height=12,
            empty_message="No department statistics available.",
        )
        self.dept_table.grid(row=1, column=0, sticky="nsew")

        sem_card = self._create_card(summaries_grid)
        sem_card.grid(row=0, column=1, sticky="nsew")
        sem_card.grid_rowconfigure(1, weight=1)
        sem_card.grid_columnconfigure(0, weight=1)

        ttk.Label(sem_card, text="Semester-Wise Summary", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, SPACING["sm"])
        )
        self.sem_table = DataTable(
            sem_card,
            columns=(
                TableColumn("semester", "Semester", width=85, anchor="center"),
                TableColumn("student_count", "Students", width=75, anchor="center"),
                TableColumn("average_attendance", "Avg Att %", width=85, anchor="center"),
                TableColumn("average_percentage", "Avg Score %", width=90, anchor="center"),
                TableColumn("average_cgpa", "Avg CGPA", width=80, anchor="center"),
                TableColumn("at_risk_count", "At Risk", width=65, anchor="center"),
            ),
            height=12,
            empty_message="No semester statistics available.",
        )
        self.sem_table.grid(row=1, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Tab 2: Top Performers & Risk Reports
    # ------------------------------------------------------------------
    def _build_rankings_risk_tab(self) -> None:
        self._rankings_risk_tab.grid_columnconfigure(0, weight=1)
        self._rankings_risk_tab.grid_rowconfigure(0, weight=1)
        self._rankings_risk_tab.grid_rowconfigure(1, weight=1)

        # Top Performers Card
        top_card = self._create_card(self._rankings_risk_tab)
        top_card.grid(row=0, column=0, sticky="nsew", pady=(SPACING["sm"], SPACING["md"]))
        top_card.grid_rowconfigure(1, weight=1)
        top_card.grid_columnconfigure(0, weight=1)

        top_header = tk.Frame(top_card, bg=COLORS["bg_card"])
        top_header.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["sm"]))

        ttk.Label(top_header, text="Top Performing Students", style="CardHeading.TLabel").pack(
            side="left"
        )

        controls = tk.Frame(top_header, bg=COLORS["bg_card"])
        controls.pack(side="right")

        ttk.Label(controls, text="Show Top:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._top_limit_combo = ttk.Combobox(
            controls,
            textvariable=self._top_limit_var,
            values=("3", "5", "10", "20", "50"),
            state="readonly",
            width=6,
            style="App.TCombobox",
        )
        self._top_limit_combo.pack(side="left", padx=(0, SPACING["sm"]))
        self._top_limit_combo.bind("<<ComboboxSelected>>", lambda _e: self.refresh_top_performers())

        StyledButton(
            controls,
            text="Refresh Ranking",
            variant="secondary",
            command=self.refresh_top_performers,
        ).pack(side="left")

        self.top_performers_table = DataTable(
            top_card,
            columns=(
                TableColumn("rank", "Rank", width=55, anchor="center", stretch=False),
                TableColumn("roll_number", "Roll No", width=105, anchor="w"),
                TableColumn("full_name", "Student Name", width=165, anchor="w"),
                TableColumn("department", "Department", width=170, anchor="w"),
                TableColumn("semester", "Sem", width=60, anchor="center", stretch=False),
                TableColumn("cgpa", "CGPA", width=70, anchor="center"),
                TableColumn("overall_percentage", "Overall %", width=85, anchor="center"),
                TableColumn("attendance_percentage", "Att %", width=75, anchor="center"),
            ),
            height=6,
            empty_message="No assessed students available for ranking.",
        )
        self.top_performers_table.grid(row=1, column=0, sticky="nsew")

        # Risk Reports Sub-Notebook Card
        risk_card = self._create_card(self._rankings_risk_tab)
        risk_card.grid(row=1, column=0, sticky="nsew")
        risk_card.grid_rowconfigure(1, weight=1)
        risk_card.grid_columnconfigure(0, weight=1)

        ttk.Label(risk_card, text="Risk Monitoring Reports", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, SPACING["xs"])
        )

        self._risk_notebook = ttk.Notebook(risk_card)
        self._risk_notebook.grid(row=1, column=0, sticky="nsew")

        att_risk_tab = tk.Frame(self._risk_notebook, bg=COLORS["bg_card"])
        acad_risk_tab = tk.Frame(self._risk_notebook, bg=COLORS["bg_card"])
        combined_risk_tab = tk.Frame(self._risk_notebook, bg=COLORS["bg_card"])

        self._risk_notebook.add(att_risk_tab, text="  Attendance Risk  ")
        self._risk_notebook.add(acad_risk_tab, text="  Academic Risk  ")
        self._risk_notebook.add(combined_risk_tab, text="  Students Requiring Attention  ")

        for tab in (att_risk_tab, acad_risk_tab, combined_risk_tab):
            tab.grid_rowconfigure(0, weight=1)
            tab.grid_columnconfigure(0, weight=1)

        self.attendance_risk_table = DataTable(
            att_risk_tab,
            columns=(
                TableColumn("roll_number", "Roll No", width=105, anchor="w"),
                TableColumn("full_name", "Student Name", width=165, anchor="w"),
                TableColumn("department", "Department", width=170, anchor="w"),
                TableColumn("semester", "Sem", width=55, anchor="center", stretch=False),
                TableColumn("total_classes", "Classes", width=70, anchor="center"),
                TableColumn("percentage", "Attendance %", width=95, anchor="center"),
                TableColumn("risk_level", "Risk Category", width=95, anchor="center"),
            ),
            height=6,
            empty_message="No students currently flagged for attendance risk.",
        )
        self.attendance_risk_table.grid(row=0, column=0, sticky="nsew")

        self.academic_risk_table = DataTable(
            acad_risk_tab,
            columns=(
                TableColumn("roll_number", "Roll No", width=105, anchor="w"),
                TableColumn("full_name", "Student Name", width=165, anchor="w"),
                TableColumn("department", "Department", width=170, anchor="w"),
                TableColumn("semester", "Sem", width=55, anchor="center", stretch=False),
                TableColumn("overall_percentage", "Overall %", width=85, anchor="center"),
                TableColumn("cgpa", "CGPA", width=70, anchor="center"),
                TableColumn("failed_subject_count", "Failed", width=65, anchor="center"),
                TableColumn("risk_level", "Risk Category", width=95, anchor="center"),
            ),
            height=6,
            empty_message="No students currently flagged for academic risk.",
        )
        self.academic_risk_table.grid(row=0, column=0, sticky="nsew")

        self.combined_risk_table = DataTable(
            combined_risk_tab,
            columns=(
                TableColumn("roll_number", "Roll No", width=105, anchor="w"),
                TableColumn("full_name", "Student Name", width=165, anchor="w"),
                TableColumn("department", "Department", width=160, anchor="w"),
                TableColumn("semester", "Sem", width=55, anchor="center", stretch=False),
                TableColumn("attendance_percentage", "Att %", width=75, anchor="center"),
                TableColumn("attendance_risk", "Attendance Risk", width=110, anchor="center"),
                TableColumn("academic_percentage", "Score %", width=75, anchor="center"),
                TableColumn("academic_risk", "Academic Risk", width=110, anchor="center"),
            ),
            height=6,
            empty_message="No students currently require intervention.",
        )
        self.combined_risk_table.grid(row=0, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Tab 3: Individual Student Report & CSV Export Center
    # ------------------------------------------------------------------
    def _build_student_export_tab(self) -> None:
        self._student_export_tab.grid_columnconfigure(0, weight=1)
        self._student_export_tab.grid_rowconfigure(3, weight=1)

        # CSV Export Center Card
        export_card = self._create_card(self._student_export_tab)
        export_card.grid(row=0, column=0, sticky="ew", pady=(SPACING["sm"], SPACING["sm"]))

        export_top = tk.Frame(export_card, bg=COLORS["bg_card"])
        export_top.pack(fill="x")

        ttk.Label(export_top, text="CSV Export Center", style="CardHeading.TLabel").pack(
            side="left"
        )
        ttk.Label(
            export_top,
            textvariable=self._export_status_var,
            style="CardMuted.TLabel",
        ).pack(side="right")

        export_btns = tk.Frame(export_card, bg=COLORS["bg_card"])
        export_btns.pack(fill="x", pady=(SPACING["sm"], 0))

        StyledButton(
            export_btns,
            text="Export Students CSV",
            variant="secondary",
            command=self.export_students_csv,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            export_btns,
            text="Export Attendance CSV",
            variant="secondary",
            command=self.export_attendance_csv,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            export_btns,
            text="Export Marks CSV",
            variant="secondary",
            command=self.export_marks_csv,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            export_btns,
            text="Export Student Performance Report CSV",
            variant="primary",
            command=self.export_selected_student_report_csv,
        ).pack(side="right")

        # Individual Student Report Selector Card
        selector_card = self._create_card(self._student_export_tab)
        selector_card.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["sm"]))

        sel_row = tk.Frame(selector_card, bg=COLORS["bg_card"])
        sel_row.pack(fill="x")

        ttk.Label(sel_row, text="Select Student:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._student_combo = ttk.Combobox(
            sel_row,
            textvariable=self._selected_student_var,
            state="readonly",
            width=34,
            style="App.TCombobox",
        )
        self._student_combo.pack(side="left", padx=(0, SPACING["md"]))
        self._student_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self.load_selected_student_report(),
        )

        ttk.Label(
            sel_row,
            textvariable=self._student_profile_var,
            style="CardMuted.TLabel",
        ).pack(side="left")

        # Individual Student KPI Strip
        stud_kpi_row = tk.Frame(self._student_export_tab, bg=COLORS["bg_main"])
        stud_kpi_row.grid(row=2, column=0, sticky="ew", pady=(0, SPACING["sm"]))
        for idx in range(4):
            stud_kpi_row.grid_columnconfigure(idx, weight=1, uniform="stud_report_kpi")

        self._sr_gpa = StatCard(stud_kpi_row, "SGPA / CGPA", "N/A", "Overall: N/A")
        self._sr_attendance = StatCard(stud_kpi_row, "ATTENDANCE", "N/A", "0 classes")
        self._sr_acad_risk = StatCard(stud_kpi_row, "ACADEMIC RISK", "No Data", "0 failed subject(s)")
        self._sr_att_risk = StatCard(stud_kpi_row, "ATTENDANCE RISK", "No Data", "Eligibility: --")

        self._sr_gpa.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["sm"]))
        self._sr_attendance.grid(row=0, column=1, sticky="nsew", padx=SPACING["sm"])
        self._sr_acad_risk.grid(row=0, column=2, sticky="nsew", padx=SPACING["sm"])
        self._sr_att_risk.grid(row=0, column=3, sticky="nsew", padx=(SPACING["sm"], 0))

        # Subject-Wise Marks & Grades | Attendance & Failed Subjects
        detail_grid = tk.Frame(self._student_export_tab, bg=COLORS["bg_main"])
        detail_grid.grid(row=3, column=0, sticky="nsew")
        detail_grid.grid_columnconfigure(0, weight=3)
        detail_grid.grid_columnconfigure(1, weight=2)
        detail_grid.grid_rowconfigure(0, weight=1)

        marks_card = self._create_card(detail_grid)
        marks_card.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["md"]))
        marks_card.grid_rowconfigure(1, weight=1)
        marks_card.grid_columnconfigure(0, weight=1)

        ttk.Label(marks_card, text="Subject-Wise Marks & Grades", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, SPACING["xs"])
        )
        self.student_marks_table = DataTable(
            marks_card,
            columns=(
                TableColumn("subject_code", "Code", width=75, anchor="w"),
                TableColumn("subject_name", "Subject", width=155, anchor="w"),
                TableColumn("semester", "Sem", width=50, anchor="center"),
                TableColumn("score_ratio", "Marks", width=90, anchor="center"),
                TableColumn("percentage", "%", width=65, anchor="center"),
                TableColumn("letter_grade", "Grade", width=60, anchor="center"),
                TableColumn("grade_points", "GP", width=50, anchor="center"),
                TableColumn("status", "Status", width=60, anchor="center"),
            ),
            height=8,
            empty_message="No academic marks recorded for this student.",
        )
        self.student_marks_table.grid(row=1, column=0, sticky="nsew")

        right_col = tk.Frame(detail_grid, bg=COLORS["bg_main"])
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_rowconfigure(0, weight=1)
        right_col.grid_rowconfigure(1, weight=1)

        att_card = self._create_card(right_col)
        att_card.grid(row=0, column=0, sticky="nsew", pady=(0, SPACING["sm"]))
        att_card.grid_rowconfigure(1, weight=1)
        att_card.grid_columnconfigure(0, weight=1)

        ttk.Label(att_card, text="Subject-Wise Attendance", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, SPACING["xs"])
        )
        self.student_att_table = DataTable(
            att_card,
            columns=(
                TableColumn("subject_code", "Code", width=75, anchor="w"),
                TableColumn("subject_name", "Subject", width=135, anchor="w"),
                TableColumn("total_classes", "Classes", width=60, anchor="center"),
                TableColumn("percentage", "Att %", width=65, anchor="center"),
                TableColumn("risk_level", "Risk", width=75, anchor="center"),
            ),
            height=4,
            empty_message="No attendance recorded for this student.",
        )
        self.student_att_table.grid(row=1, column=0, sticky="nsew")

        failed_card = self._create_card(right_col)
        failed_card.grid(row=1, column=0, sticky="nsew")
        failed_card.grid_rowconfigure(1, weight=1)
        failed_card.grid_columnconfigure(0, weight=1)

        ttk.Label(failed_card, text="Failed Subjects", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w", pady=(0, SPACING["xs"])
        )
        self.student_failed_table = DataTable(
            failed_card,
            columns=(
                TableColumn("subject_code", "Code", width=80, anchor="w"),
                TableColumn("subject_name", "Subject", width=155, anchor="w"),
                TableColumn("percentage", "%", width=70, anchor="center"),
            ),
            height=4,
            empty_message="No failed subjects.",
        )
        self.student_failed_table.grid(row=1, column=0, sticky="nsew")

    # ------------------------------------------------------------------
    # Data Refresh Methods
    # ------------------------------------------------------------------
    def _refresh_overview_and_summaries(self) -> None:
        try:
            stats = self._analytics_service.get_overall_statistics()
            dept_rows = self._analytics_service.get_department_summary()
            sem_rows = self._analytics_service.get_semester_summary()
        except AppError as exc:
            logger.exception("Failed to load institutional overview: %s", exc)
            messagebox.showerror("Reports Error", str(exc))
            return

        total_students = int(stats["total_students"])
        total_subjects = int(stats["total_subjects"])
        att_tracked = int(stats["students_with_attendance"])
        marks_tracked = int(stats["students_with_marks"])

        self._kpi_total_students.set_value(
            str(total_students),
            f"{total_subjects} curriculum subjects",
        )

        if att_tracked > 0:
            avg_att = float(stats["average_attendance_percentage"])
            self._kpi_avg_attendance.set_value(
                f"{avg_att:.1f}%",
                f"{att_tracked} student(s) tracked",
                COLORS["success"] if avg_att >= 75.0 else COLORS["danger"],
            )
        else:
            self._kpi_avg_attendance.set_value("N/A", "0 students tracked", COLORS["text_muted"])

        if marks_tracked > 0:
            avg_pct = float(stats["average_academic_percentage"])
            avg_cgpa = float(stats["average_cgpa"])
            self._kpi_avg_academic.set_value(
                f"{avg_pct:.1f}%",
                f"Avg CGPA: {avg_cgpa:.2f} / 10",
                COLORS["accent"],
            )
        else:
            self._kpi_avg_academic.set_value("N/A", "Avg CGPA: N/A", COLORS["text_muted"])

        total_risk = int(stats["total_at_risk_students"])
        self._kpi_risk_counts.set_value(
            str(total_risk),
            f"{stats['attendance_risk_count']} attendance | {stats['academic_risk_count']} academic",
            COLORS["danger"] if total_risk > 0 else COLORS["success"],
        )

        self.dept_table.set_rows(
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

        self.sem_table.set_rows(
            [
                {
                    "semester": f"Sem {item['semester']}",
                    "student_count": item["student_count"],
                    "average_attendance": f"{float(item['average_attendance']):.1f}%",
                    "average_percentage": f"{float(item['average_percentage']):.1f}%",
                    "average_cgpa": f"{float(item['average_cgpa']):.2f}",
                    "at_risk_count": item["at_risk_count"],
                }
                for item in sem_rows
            ]
        )

    def refresh_top_performers(self) -> None:
        """Reload top performer rankings using the selected display limit."""
        try:
            limit = int(self._top_limit_var.get())
            ranked = self._analytics_service.get_top_performing_students(limit=limit)
        except (ValueError, AppError) as exc:
            logger.exception("Failed to load top performers: %s", exc)
            messagebox.showerror("Ranking Error", str(exc))
            return

        self.top_performers_table.set_rows(
            [
                {
                    "rank": item["rank"],
                    "roll_number": item["student"].roll_number,
                    "full_name": item["student"].full_name,
                    "department": item["student"].department,
                    "semester": f"Sem {item['student'].semester}",
                    "cgpa": f"{float(item['cgpa']):.2f}",
                    "overall_percentage": f"{float(item['overall_percentage']):.1f}%",
                    "attendance_percentage": f"{float(item['attendance_percentage']):.1f}%",
                }
                for item in ranked
            ]
        )

    def _refresh_risk_reports(self) -> None:
        try:
            risk = self._analytics_service.get_risk_report()
        except AppError as exc:
            logger.exception("Failed to load risk reports: %s", exc)
            messagebox.showerror("Risk Report Error", str(exc))
            return

        self.attendance_risk_table.set_rows(
            [
                {
                    "roll_number": item["student"].roll_number,
                    "full_name": item["student"].full_name,
                    "department": item["student"].department,
                    "semester": f"Sem {item['student'].semester}",
                    "total_classes": item["total_classes"],
                    "percentage": f"{float(item['percentage']):.1f}%",
                    "risk_level": item["risk_level"],
                }
                for item in risk["attendance_risk"]
            ]
        )

        self.academic_risk_table.set_rows(
            [
                {
                    "roll_number": item["student"].roll_number,
                    "full_name": item["student"].full_name,
                    "department": item["student"].department,
                    "semester": f"Sem {item['student'].semester}",
                    "overall_percentage": f"{float(item['overall_percentage']):.1f}%",
                    "cgpa": f"{float(item['cgpa']):.2f}",
                    "failed_subject_count": item["failed_subject_count"],
                    "risk_level": item["risk_level"],
                }
                for item in risk["academic_risk"]
            ]
        )

        self.combined_risk_table.set_rows(
            [
                {
                    "roll_number": item["student"].roll_number,
                    "full_name": item["student"].full_name,
                    "department": item["student"].department,
                    "semester": f"Sem {item['student'].semester}",
                    "attendance_percentage": (
                        f"{float(item['attendance_percentage']):.1f}%"
                        if item["attendance_percentage"] is not None
                        else "N/A"
                    ),
                    "attendance_risk": item["attendance_risk"],
                    "academic_percentage": (
                        f"{float(item['academic_percentage']):.1f}%"
                        if item["academic_percentage"] is not None
                        else "N/A"
                    ),
                    "academic_risk": item["academic_risk"],
                }
                for item in risk["combined_risk"]
            ]
        )

    def load_selected_student_report(self) -> None:
        """Load the individual student performance report for the selected student."""
        student = self._student_by_label.get(self._selected_student_var.get())
        if student is None or student.id is None:
            self._student_profile_var.set("No students registered yet.")
            self._sr_gpa.set_value("N/A", "Overall: N/A", COLORS["text_muted"])
            self._sr_attendance.set_value("N/A", "0 classes", COLORS["text_muted"])
            self._sr_acad_risk.set_value("No Data", "0 failed subject(s)", COLORS["text_muted"])
            self._sr_att_risk.set_value("No Data", "Eligibility: --", COLORS["text_muted"])
            self.student_marks_table.set_rows([])
            self.student_att_table.set_rows([])
            self.student_failed_table.set_rows([])
            return

        try:
            report = self._analytics_service.get_student_performance_report(student.id)
        except AppError as exc:
            logger.exception("Failed to load student report: %s", exc)
            messagebox.showerror("Student Report Error", str(exc))
            return

        att: dict[str, object] = report["attendance_summary"]  # type: ignore[assignment]
        acad: dict[str, object] = report["academic_summary"]  # type: ignore[assignment]
        subj_att: list[dict[str, object]] = report["subject_attendance"]  # type: ignore[assignment]
        subj_marks: list[dict[str, object]] = acad["subject_summaries"]  # type: ignore[assignment]
        failed_list: list[dict[str, object]] = acad["failed_subjects"]  # type: ignore[assignment]

        self._student_profile_var.set(
            f"{student.department} | Semester {student.semester} | {student.email}"
        )

        if int(acad["subject_count"]) > 0:
            self._sr_gpa.set_value(
                f"{float(acad['sgpa']):.2f} / {float(acad['cgpa']):.2f}",
                f"Overall: {float(acad['overall_percentage']):.1f}% ({acad['overall_grade']})",
                COLORS["accent"],
            )
        else:
            self._sr_gpa.set_value("N/A", "No marks recorded", COLORS["text_muted"])

        total_classes = int(att["total_classes"])
        if total_classes > 0:
            self._sr_attendance.set_value(
                f"{float(att['percentage']):.1f}%",
                f"{att['present_count']}P / {att['absent_count']}A / {att['late_count']}L ({total_classes})",
                COLORS["success"] if att["is_eligible"] else COLORS["danger"],
            )
        else:
            self._sr_attendance.set_value("N/A", "0 classes recorded", COLORS["text_muted"])

        risk_colors = {
            "Good": COLORS["success"],
            "Warning": COLORS["warning"],
            "Critical": COLORS["danger"],
            "No Data": COLORS["text_muted"],
        }
        acad_risk = str(acad["risk_level"])
        self._sr_acad_risk.set_value(
            acad_risk,
            f"{acad['failed_subject_count']} failed subject(s)",
            risk_colors.get(acad_risk, COLORS["text_muted"]),
        )

        att_risk = str(att["risk_level"])
        elig_text = "Eligible" if att["is_eligible"] else "Not Eligible"
        self._sr_att_risk.set_value(
            att_risk,
            f"Exam status: {elig_text}",
            risk_colors.get(att_risk, COLORS["text_muted"]),
        )

        self.student_marks_table.set_rows(
            [
                {
                    "subject_code": item["subject_code"],
                    "subject_name": item["subject_name"],
                    "semester": f"Sem {item['semester']}",
                    "score_ratio": f"{float(item['total_obtained']):g} / {float(item['total_max']):g}",
                    "percentage": f"{float(item['percentage']):.1f}%",
                    "letter_grade": item["letter_grade"],
                    "grade_points": f"{float(item['grade_points']):.1f}",
                    "status": "Pass" if item["passed"] else "Fail",
                }
                for item in subj_marks
            ]
        )

        self.student_att_table.set_rows(
            [
                {
                    "subject_code": item["subject_code"],
                    "subject_name": item["subject_name"],
                    "total_classes": item["total_classes"],
                    "percentage": f"{float(item['percentage']):.1f}%",
                    "risk_level": item["risk_level"],
                }
                for item in subj_att
            ]
        )

        self.student_failed_table.set_rows(
            [
                {
                    "subject_code": item["subject_code"],
                    "subject_name": item["subject_name"],
                    "percentage": f"{float(item['percentage']):.1f}%",
                }
                for item in failed_list
            ]
        )

    # ------------------------------------------------------------------
    # CSV Export Actions
    # ------------------------------------------------------------------
    def _prompt_and_export(
        self,
        default_filename: str,
        title: str,
        exporter: Callable[[Path], Path],
    ) -> Path | None:
        EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
        chosen = filedialog.asksaveasfilename(
            parent=self,
            title=title,
            initialdir=str(EXPORTS_DIR),
            initialfile=default_filename,
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
            confirmoverwrite=False,
        )
        if not chosen:
            return None

        target_path = Path(chosen)
        if target_path.exists():
            overwrite = messagebox.askyesno(
                "Confirm File Overwrite",
                f"The file '{target_path.name}' already exists.\n\nDo you want to overwrite it?",
                icon="warning",
            )
            if not overwrite:
                self._export_status_var.set("Export cancelled (existing file preserved).")
                return None

        try:
            exported = exporter(target_path)
        except AppError as exc:
            logger.exception("CSV export failed: %s", exc)
            self._export_status_var.set(f"Export failed: {exc}")
            messagebox.showerror("Export Error", str(exc))
            return None

        self._export_status_var.set(f"Exported: {exported.name}")
        messagebox.showinfo("Export Complete", f"Report exported successfully to:\n{exported}")
        return exported

    def export_students_csv(self) -> Path | None:
        """Prompt for destination path and export student directory CSV."""
        return self._prompt_and_export(
            "students_export.csv",
            "Export Students to CSV",
            lambda path: self._export_service.export_students_csv(path),
        )

    def export_attendance_csv(self) -> Path | None:
        """Prompt for destination path and export attendance log CSV."""
        return self._prompt_and_export(
            "attendance_export.csv",
            "Export Attendance to CSV",
            lambda path: self._export_service.export_attendance_csv(path),
        )

    def export_marks_csv(self) -> Path | None:
        """Prompt for destination path and export academic marks CSV."""
        return self._prompt_and_export(
            "marks_export.csv",
            "Export Marks to CSV",
            lambda path: self._export_service.export_marks_csv(path),
        )

    def export_selected_student_report_csv(self) -> Path | None:
        """Prompt for destination path and export selected student's performance CSV."""
        student = self._student_by_label.get(self._selected_student_var.get())
        if student is None or student.id is None:
            messagebox.showinfo(
                "No Student Selected",
                "Please register and select a student before exporting an individual performance report.",
            )
            return None

        return self._prompt_and_export(
            f"{student.roll_number}_performance_report.csv",
            "Export Student Performance Report to CSV",
            lambda path: self._export_service.export_student_performance_report_csv(
                student.id, path
            ),
        )

    # ------------------------------------------------------------------
    # Shared Lifecycle
    # ------------------------------------------------------------------
    @staticmethod
    def _create_card(parent: tk.Misc) -> tk.Frame:
        return tk.Frame(
            parent,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=DIMENSIONS["card_pad_x"],
            pady=DIMENSIONS["card_pad_y"],
        )

    def refresh(self) -> None:
        """Reload all analytics cards, rankings, risk reports, and student selector."""
        try:
            self._students = self._student_service.get_all_students()
        except AppError as exc:
            logger.exception("Failed to refresh student selector in reports: %s", exc)
            messagebox.showerror("Load Error", str(exc))
            return

        self._student_by_label = {
            f"{s.roll_number} - {s.full_name} (Sem {s.semester})": s
            for s in self._students
        }
        labels = list(self._student_by_label.keys())
        self._student_combo.configure(values=labels)
        if labels and self._selected_student_var.get() not in self._student_by_label:
            self._selected_student_var.set(labels[0])
        elif not labels:
            self._selected_student_var.set("")

        self._refresh_overview_and_summaries()
        self.refresh_top_performers()
        self._refresh_risk_reports()
        self.load_selected_student_report()
