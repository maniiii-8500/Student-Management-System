"""Attendance Management view: bulk marking, summaries, risk alerts, and history."""

from datetime import date, timedelta
import tkinter as tk
from tkinter import messagebox, ttk

from src.config import (
    ATTENDANCE_STATUSES,
    ATTENDANCE_WARNING_THRESHOLD,
    COLORS,
    FONTS,
)
from src.models.entities import AttendanceRecord, Student, Subject
from src.services.attendance_service import AttendanceService
from src.services.student_service import StudentService
from src.ui.theme import DIMENSIONS, SPACING
from src.ui.widgets.data_table import DataTable, TableColumn
from src.ui.widgets.form_controls import StyledButton
from src.utils.exceptions import AppError, ValidationError
from src.utils.logger import setup_logger
from src.utils.validators import validate_date

logger = setup_logger("sms.ui.attendance")

ALL_STUDENTS_OPTION = "All Students"
ALL_SUBJECTS_OPTION = "All Subjects"


class AttendanceView(tk.Frame):
    """Workspace for recording class attendance, viewing summaries, and auditing history."""

    def __init__(
        self,
        parent: tk.Misc,
        attendance_service: AttendanceService,
        student_service: StudentService,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg_main"])
        self._attendance_service = attendance_service
        self._student_service = student_service

        self._subjects: list[Subject] = []
        self._subject_by_label: dict[str, Subject] = {}
        self._students: list[Student] = []
        self._student_by_label: dict[str, Student] = {}

        # Entry tab state
        self._loaded_students: list[Student] = []
        self._loaded_subject: Subject | None = None
        self._loaded_date: str | None = None
        self._existing_record_count: int = 0
        self._row_status_vars: dict[int, tk.StringVar] = {}
        self._row_remark_vars: dict[int, tk.StringVar] = {}

        # Form variables
        self._entry_subject_var = tk.StringVar()
        self._entry_date_var = tk.StringVar(value=date.today().isoformat())
        self._entry_status_msg = tk.StringVar(
            value="Select a subject and date, then click 'Load Students'."
        )

        # Summary tab variables
        self._summary_student_var = tk.StringVar()
        self._summary_subject_var = tk.StringVar()
        self._student_kpi_var = tk.StringVar(value="Select a student to view attendance summary.")
        self._student_risk_var = tk.StringVar(value="Status: --")
        self._subject_kpi_var = tk.StringVar(value="Select a subject to view attendance summary.")

        # History tab variables
        self._hist_student_var = tk.StringVar(value=ALL_STUDENTS_OPTION)
        self._hist_subject_var = tk.StringVar(value=ALL_SUBJECTS_OPTION)
        self._hist_start_var = tk.StringVar(
            value=(date.today() - timedelta(days=30)).isoformat()
        )
        self._hist_end_var = tk.StringVar(value=date.today().isoformat())
        self._hist_count_var = tk.StringVar(value="0 records")

        self._build_layout()
        self.refresh()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._notebook = ttk.Notebook(self)
        self._notebook.grid(row=0, column=0, sticky="nsew")

        self._entry_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])
        self._summary_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])
        self._history_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])

        self._notebook.add(self._entry_tab, text="  Mark Attendance  ")
        self._notebook.add(self._summary_tab, text="  Attendance Summaries  ")
        self._notebook.add(self._history_tab, text="  Attendance History  ")

        self._build_entry_tab()
        self._build_summary_tab()
        self._build_history_tab()

    # ------------------------------------------------------------------
    # Tab 1: Mark Attendance
    # ------------------------------------------------------------------
    def _build_entry_tab(self) -> None:
        self._entry_tab.grid_columnconfigure(0, weight=1)
        self._entry_tab.grid_rowconfigure(2, weight=1)

        controls = self._create_card(self._entry_tab)
        controls.grid(row=0, column=0, sticky="ew", pady=(SPACING["sm"], SPACING["sm"]))

        left = tk.Frame(controls, bg=COLORS["bg_card"])
        left.pack(side="left", fill="x", expand=True)

        ttk.Label(left, text="Subject:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._entry_subject_combo = ttk.Combobox(
            left,
            textvariable=self._entry_subject_var,
            state="readonly",
            width=36,
            style="App.TCombobox",
        )
        self._entry_subject_combo.pack(side="left", padx=(0, SPACING["md"]))

        ttk.Label(left, text="Date (YYYY-MM-DD):", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._entry_date_entry = ttk.Entry(
            left,
            textvariable=self._entry_date_var,
            width=14,
            style="App.TEntry",
        )
        self._entry_date_entry.pack(side="left", padx=(0, SPACING["sm"]))

        StyledButton(
            left,
            text="Load Students",
            variant="secondary",
            command=self.load_students,
        ).pack(side="left")

        right = tk.Frame(controls, bg=COLORS["bg_card"])
        right.pack(side="right")

        StyledButton(
            right,
            text="Select All Present",
            variant="secondary",
            command=self.select_all_present,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            right,
            text="Save Attendance",
            variant="primary",
            command=self.save_attendance,
        ).pack(side="left")

        # Status banner
        self._entry_banner = tk.Frame(
            self._entry_tab,
            bg="#EFF6FF",
            highlightbackground="#BFDBFE",
            highlightthickness=1,
        )
        self._entry_banner.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["sm"]))
        self._entry_banner_label = tk.Label(
            self._entry_banner,
            textvariable=self._entry_status_msg,
            bg="#EFF6FF",
            fg="#1E3A8A",
            font=FONTS["body"],
            anchor="w",
            padx=DIMENSIONS["card_pad_x"],
            pady=SPACING["xs"],
        )
        self._entry_banner_label.pack(fill="x")

        # Scrollable student attendance roster card
        roster_card = self._create_card(self._entry_tab)
        roster_card.grid(row=2, column=0, sticky="nsew")
        roster_card.grid_rowconfigure(1, weight=1)
        roster_card.grid_columnconfigure(0, weight=1)

        header = tk.Frame(roster_card, bg="#F1F5F9")
        header.grid(row=0, column=0, columnspan=2, sticky="ew")
        for col_idx, (title, width) in enumerate(
            [
                ("Roll No", 120),
                ("Student Name", 220),
                ("Department", 210),
                ("Status (Present / Absent / Late)", 260),
                ("Remarks", 200),
            ]
        ):
            header.grid_columnconfigure(col_idx, weight=1 if col_idx in (1, 2, 4) else 0, minsize=width)
            tk.Label(
                header,
                text=title,
                bg="#F1F5F9",
                fg=COLORS["text_primary"],
                font=FONTS["body_bold"],
                anchor="w",
                padx=SPACING["sm"],
                pady=SPACING["xs"],
            ).grid(row=0, column=col_idx, sticky="ew")

        self._roster_canvas = tk.Canvas(
            roster_card,
            bg=COLORS["bg_card"],
            highlightthickness=0,
        )
        roster_scroll = ttk.Scrollbar(
            roster_card,
            orient="vertical",
            command=self._roster_canvas.yview,
        )
        self._roster_canvas.configure(yscrollcommand=roster_scroll.set)
        self._roster_canvas.grid(row=1, column=0, sticky="nsew")
        roster_scroll.grid(row=1, column=1, sticky="ns")

        self._roster_inner = tk.Frame(self._roster_canvas, bg=COLORS["bg_card"])
        self._roster_window_id = self._roster_canvas.create_window(
            (0, 0), window=self._roster_inner, anchor="nw"
        )
        self._roster_inner.bind(
            "<Configure>",
            lambda _e: self._roster_canvas.configure(
                scrollregion=self._roster_canvas.bbox("all")
            ),
        )
        self._roster_canvas.bind(
            "<Configure>",
            lambda e: self._roster_canvas.itemconfigure(self._roster_window_id, width=e.width),
        )

    def _set_entry_banner(self, message: str, tone: str = "info") -> None:
        palettes = {
            "info": ("#EFF6FF", "#BFDBFE", "#1E3A8A"),
            "warning": ("#FFFBEB", "#FDE68A", "#92400E"),
            "success": ("#F0FDF4", "#BBF7D0", "#166534"),
            "error": ("#FEF2F2", "#FECACA", COLORS["danger"]),
        }
        bg, border, fg = palettes.get(tone, palettes["info"])
        self._entry_status_msg.set(message)
        self._entry_banner.configure(bg=bg, highlightbackground=border)
        self._entry_banner_label.configure(bg=bg, fg=fg)

    def _clear_roster_rows(self) -> None:
        for child in self._roster_inner.winfo_children():
            child.destroy()
        self._row_status_vars.clear()
        self._row_remark_vars.clear()

    def _render_roster_empty(self, message: str) -> None:
        self._clear_roster_rows()
        ttk.Label(
            self._roster_inner,
            text=message,
            style="CardMuted.TLabel",
            padding=(SPACING["lg"], SPACING["xl"]),
        ).pack(anchor="center")

    def load_students(self) -> None:
        """Load students enrolled in the selected subject's semester and prefill existing records."""
        subject = self._subject_by_label.get(self._entry_subject_var.get())
        if subject is None or subject.id is None:
            self._set_entry_banner("Please select a valid subject.", tone="error")
            return

        try:
            validated_date = validate_date(
                self._entry_date_var.get(),
                field_label="Attendance date",
                field_name="attendance_date",
                allow_future=False,
            )
            students = self._student_service.filter_students(semester=subject.semester)
            existing_summary = self._attendance_service.get_subject_attendance_summary(
                subject.id,
                attendance_date=validated_date,
            )
        except ValidationError as exc:
            self._set_entry_banner(str(exc), tone="error")
            messagebox.showerror("Validation Error", str(exc))
            return
        except AppError as exc:
            logger.exception("Failed to load attendance roster: %s", exc)
            self._set_entry_banner(str(exc), tone="error")
            messagebox.showerror("Load Error", str(exc))
            return

        existing_records: list[AttendanceRecord] = existing_summary["records"]  # type: ignore[assignment]
        existing_by_student = {rec.student_id: rec for rec in existing_records}

        self._loaded_subject = subject
        self._loaded_date = validated_date
        self._loaded_students = students
        self._existing_record_count = len(existing_records)

        if not students:
            self._render_roster_empty(
                f"No students enrolled in Semester {subject.semester} for {subject.subject_code}."
            )
            self._set_entry_banner(
                f"No students found in Semester {subject.semester}.",
                tone="warning",
            )
            return

        self._clear_roster_rows()
        for col_idx, min_w in enumerate((120, 220, 210, 260, 200)):
            self._roster_inner.grid_columnconfigure(
                col_idx, weight=1 if col_idx in (1, 2, 4) else 0, minsize=min_w
            )

        for row_idx, student in enumerate(students):
            if student.id is None:
                continue
            bg = COLORS["row_even"] if row_idx % 2 == 0 else COLORS["row_odd"]
            prior = existing_by_student.get(student.id)

            status_var = tk.StringVar(value=prior.status if prior else "Present")
            remark_var = tk.StringVar(value=prior.remarks if prior else "")
            self._row_status_vars[student.id] = status_var
            self._row_remark_vars[student.id] = remark_var

            for col_idx, text in enumerate((student.roll_number, student.full_name, student.department)):
                tk.Label(
                    self._roster_inner,
                    text=text,
                    bg=bg,
                    fg=COLORS["text_primary"],
                    font=FONTS["body"],
                    anchor="w",
                    padx=SPACING["sm"],
                    pady=SPACING["xs"],
                ).grid(row=row_idx, column=col_idx, sticky="nsew")

            radio_cell = tk.Frame(self._roster_inner, bg=bg, padx=SPACING["xs"])
            radio_cell.grid(row=row_idx, column=3, sticky="nsew")
            for status_opt in ATTENDANCE_STATUSES:
                tk.Radiobutton(
                    radio_cell,
                    text=status_opt,
                    value=status_opt,
                    variable=status_var,
                    bg=bg,
                    activebackground=bg,
                    fg=COLORS["text_primary"],
                    font=FONTS["small"],
                    selectcolor=COLORS["bg_card"],
                ).pack(side="left", padx=(0, SPACING["xs"]))

            remark_cell = tk.Frame(self._roster_inner, bg=bg, padx=SPACING["xs"], pady=3)
            remark_cell.grid(row=row_idx, column=4, sticky="nsew")
            ttk.Entry(
                remark_cell,
                textvariable=remark_var,
                style="App.TEntry",
            ).pack(fill="x")

        if self._existing_record_count > 0:
            self._set_entry_banner(
                (
                    f"Existing attendance loaded for {subject.subject_code} on {validated_date} "
                    f"({self._existing_record_count} record(s)). Saving will ask before updating."
                ),
                tone="warning",
            )
        else:
            self._set_entry_banner(
                f"Loaded {len(students)} Semester {subject.semester} student(s) for {subject.subject_code} ({validated_date}).",
                tone="info",
            )

    def select_all_present(self) -> None:
        """Set all currently loaded student rows to Present."""
        if not self._row_status_vars:
            messagebox.showinfo("No Students Loaded", "Load students for a subject first.")
            return
        for var in self._row_status_vars.values():
            var.set("Present")

    def save_attendance(self, confirm_overwrite: bool | None = None) -> bool:
        """Validate and save bulk attendance atomically, confirming before overwriting existing dates."""
        if self._loaded_subject is None or self._loaded_subject.id is None:
            messagebox.showinfo("No Roster Loaded", "Please click 'Load Students' first.")
            return False

        selected_subject = self._subject_by_label.get(self._entry_subject_var.get())
        if selected_subject is not None and selected_subject.id != self._loaded_subject.id:
            messagebox.showinfo(
                "Subject Changed",
                "The selected subject changed. Please click 'Load Students' before saving.",
            )
            return False

        if not self._loaded_students:
            messagebox.showinfo("No Students", "There are no students to record attendance for.")
            return False

        try:
            validated_date = validate_date(
                self._entry_date_var.get(),
                field_label="Attendance date",
                field_name="attendance_date",
                allow_future=False,
            )
            existing_summary = self._attendance_service.get_subject_attendance_summary(
                self._loaded_subject.id,
                attendance_date=validated_date,
            )
        except ValidationError as exc:
            self._set_entry_banner(str(exc), tone="error")
            messagebox.showerror("Validation Error", str(exc))
            return False
        except AppError as exc:
            self._set_entry_banner(str(exc), tone="error")
            messagebox.showerror("Save Error", str(exc))
            return False

        existing_count = int(existing_summary["total_records"])
        if existing_count > 0:
            if confirm_overwrite is None:
                proceed = messagebox.askyesno(
                    "Confirm Attendance Correction",
                    (
                        f"Attendance records already exist for {self._loaded_subject.subject_code} "
                        f"on {validated_date} ({existing_count} record(s)).\n\n"
                        "Do you want to update those existing records?"
                    ),
                    icon="warning",
                )
            else:
                proceed = confirm_overwrite

            if not proceed:
                self._set_entry_banner("Save cancelled. Existing attendance records were not modified.", tone="info")
                return False

        entries: list[dict[str, object]] = []
        for student in self._loaded_students:
            if student.id is None:
                continue
            status_val = self._row_status_vars[student.id].get()
            remark_val = self._row_remark_vars[student.id].get()
            entries.append(
                {
                    "student_id": student.id,
                    "status": status_val,
                    "remarks": remark_val,
                }
            )

        try:
            saved = self._attendance_service.record_bulk_attendance(
                subject_id=self._loaded_subject.id,
                attendance_date=validated_date,
                entries=entries,
            )
        except AppError as exc:
            logger.exception("Bulk attendance save failed: %s", exc)
            self._set_entry_banner(str(exc), tone="error")
            messagebox.showerror("Attendance Save Error", str(exc))
            return False

        self._existing_record_count = len(saved)
        self._loaded_date = validated_date
        self._set_entry_banner(
            f"Saved attendance for {len(saved)} student(s) in {self._loaded_subject.subject_code} on {validated_date}.",
            tone="success",
        )
        self._refresh_summaries()
        self.apply_history_filter()
        return True

    # ------------------------------------------------------------------
    # Tab 2: Attendance Summaries
    # ------------------------------------------------------------------
    def _build_summary_tab(self) -> None:
        self._summary_tab.grid_columnconfigure(0, weight=3)
        self._summary_tab.grid_columnconfigure(1, weight=2)
        self._summary_tab.grid_rowconfigure(0, weight=1)

        # Left: Student-wise summary
        student_card = self._create_card(self._summary_tab)
        student_card.grid(
            row=0,
            column=0,
            sticky="nsew",
            padx=(0, SPACING["md"]),
            pady=(SPACING["sm"], 0),
        )
        student_card.grid_rowconfigure(2, weight=1)
        student_card.grid_columnconfigure(0, weight=1)

        top = tk.Frame(student_card, bg=COLORS["bg_card"])
        top.grid(row=0, column=0, sticky="ew")
        ttk.Label(top, text="Student-Wise Summary", style="CardHeading.TLabel").pack(side="left")

        self._summary_student_combo = ttk.Combobox(
            top,
            textvariable=self._summary_student_var,
            state="readonly",
            width=30,
            style="App.TCombobox",
        )
        self._summary_student_combo.pack(side="right")
        self._summary_student_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._load_selected_student_summary(),
        )

        kpi_strip = tk.Frame(student_card, bg=COLORS["bg_card"], pady=SPACING["sm"])
        kpi_strip.grid(row=1, column=0, sticky="ew")
        ttk.Label(
            kpi_strip,
            textvariable=self._student_kpi_var,
            style="CardBody.TLabel",
        ).pack(side="left")
        self._student_risk_badge = tk.Label(
            kpi_strip,
            textvariable=self._student_risk_var,
            bg="#F1F5F9",
            fg=COLORS["text_primary"],
            font=FONTS["body_bold"],
            padx=SPACING["sm"],
            pady=2,
        )
        self._student_risk_badge.pack(side="right")

        self._student_summary_table = DataTable(
            student_card,
            columns=(
                TableColumn("subject_code", "Code", width=80, anchor="w"),
                TableColumn("subject_name", "Subject", width=170, anchor="w"),
                TableColumn("total_classes", "Classes", width=65, anchor="center"),
                TableColumn("present_count", "Present", width=65, anchor="center"),
                TableColumn("absent_count", "Absent", width=65, anchor="center"),
                TableColumn("late_count", "Late", width=55, anchor="center"),
                TableColumn("percentage", "Att %", width=70, anchor="center"),
                TableColumn("risk_level", "Risk", width=80, anchor="center"),
            ),
            height=10,
            empty_message="No attendance recorded for this student yet.",
        )
        self._student_summary_table.grid(row=2, column=0, sticky="nsew")

        # Right: Subject summary + At-risk students
        right_col = tk.Frame(self._summary_tab, bg=COLORS["bg_main"])
        right_col.grid(row=0, column=1, sticky="nsew", pady=(SPACING["sm"], 0))
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_rowconfigure(1, weight=1)

        subject_card = self._create_card(right_col)
        subject_card.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["md"]))

        sub_top = tk.Frame(subject_card, bg=COLORS["bg_card"])
        sub_top.pack(fill="x")
        ttk.Label(sub_top, text="Subject-Wise Summary", style="CardHeading.TLabel").pack(side="left")
        self._summary_subject_combo = ttk.Combobox(
            sub_top,
            textvariable=self._summary_subject_var,
            state="readonly",
            width=26,
            style="App.TCombobox",
        )
        self._summary_subject_combo.pack(side="right")
        self._summary_subject_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._load_selected_subject_summary(),
        )

        ttk.Label(
            subject_card,
            textvariable=self._subject_kpi_var,
            style="CardBody.TLabel",
            wraplength=420,
            justify="left",
        ).pack(anchor="w", pady=(SPACING["sm"], 0))

        risk_card = self._create_card(right_col)
        risk_card.grid(row=1, column=0, sticky="nsew")
        risk_card.grid_rowconfigure(1, weight=1)
        risk_card.grid_columnconfigure(0, weight=1)

        ttk.Label(
            risk_card,
            text=f"Attendance Alerts (< {ATTENDANCE_WARNING_THRESHOLD:.0f}%)",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, SPACING["sm"]))

        self._risk_table = DataTable(
            risk_card,
            columns=(
                TableColumn("roll_number", "Roll No", width=95, anchor="w"),
                TableColumn("full_name", "Student", width=130, anchor="w"),
                TableColumn("total_classes", "Classes", width=65, anchor="center"),
                TableColumn("percentage", "Att %", width=70, anchor="center"),
                TableColumn("risk_level", "Risk", width=80, anchor="center"),
            ),
            height=8,
            empty_message="No students currently flagged for attendance risk.",
        )
        self._risk_table.grid(row=1, column=0, sticky="nsew")

    def _refresh_summaries(self) -> None:
        self._load_selected_student_summary()
        self._load_selected_subject_summary()
        try:
            flagged = self._attendance_service.get_students_below_threshold(
                threshold=ATTENDANCE_WARNING_THRESHOLD
            )
        except AppError as exc:
            logger.exception("Failed to load attendance risk list: %s", exc)
            return

        self._risk_table.set_rows(
            [
                {
                    "roll_number": item["student"].roll_number,
                    "full_name": item["student"].full_name,
                    "total_classes": item["total_classes"],
                    "percentage": f"{float(item['percentage']):.1f}%",
                    "risk_level": item["risk_level"],
                }
                for item in flagged
            ]
        )

    def _load_selected_student_summary(self) -> None:
        student = self._student_by_label.get(self._summary_student_var.get())
        if student is None or student.id is None:
            self._student_kpi_var.set("No students registered yet.")
            self._student_risk_var.set("Status: --")
            self._student_risk_badge.configure(bg="#F1F5F9", fg=COLORS["text_muted"])
            self._student_summary_table.set_rows([])
            return

        try:
            overall = self._attendance_service.get_student_attendance_summary(student.id)
            per_subject = self._attendance_service.get_student_subject_wise_attendance(student.id)
        except AppError as exc:
            logger.exception("Failed to load student attendance summary: %s", exc)
            messagebox.showerror("Summary Error", str(exc))
            return

        eligibility = "Eligible" if overall["is_eligible"] else "Not Eligible"
        self._student_kpi_var.set(
            f"Overall: {float(overall['percentage']):.1f}%  |  "
            f"Present: {overall['present_count']}  Absent: {overall['absent_count']}  "
            f"Late: {overall['late_count']}  |  {eligibility}"
        )
        risk = str(overall["risk_level"])
        self._student_risk_var.set(f"Risk: {risk}")
        badge_colors = {
            "Good": ("#F0FDF4", "#166534"),
            "Warning": ("#FFFBEB", "#92400E"),
            "Critical": ("#FEF2F2", COLORS["danger"]),
            "No Data": ("#F1F5F9", COLORS["text_muted"]),
        }
        bg, fg = badge_colors.get(risk, ("#F1F5F9", COLORS["text_primary"]))
        self._student_risk_badge.configure(bg=bg, fg=fg)

        self._student_summary_table.set_rows(
            [
                {
                    "subject_code": item["subject_code"],
                    "subject_name": item["subject_name"],
                    "total_classes": item["total_classes"],
                    "present_count": item["present_count"],
                    "absent_count": item["absent_count"],
                    "late_count": item["late_count"],
                    "percentage": f"{float(item['percentage']):.1f}%",
                    "risk_level": item["risk_level"],
                }
                for item in per_subject
            ]
        )

    def _load_selected_subject_summary(self) -> None:
        subject = self._subject_by_label.get(self._summary_subject_var.get())
        if subject is None or subject.id is None:
            self._subject_kpi_var.set("No subject selected.")
            return

        try:
            summary = self._attendance_service.get_subject_attendance_summary(subject.id)
        except AppError as exc:
            logger.exception("Failed to load subject summary: %s", exc)
            messagebox.showerror("Subject Summary Error", str(exc))
            return

        self._subject_kpi_var.set(
            f"{summary['subject_code']} ({summary['subject_name']}) - Sem {summary['semester']}\n"
            f"Records: {summary['total_records']}  |  Present: {summary['present_count']}  |  "
            f"Absent: {summary['absent_count']}  |  Late: {summary['late_count']}  |  "
            f"Rate: {float(summary['percentage']):.1f}%"
        )

    # ------------------------------------------------------------------
    # Tab 3: Attendance History
    # ------------------------------------------------------------------
    def _build_history_tab(self) -> None:
        self._history_tab.grid_columnconfigure(0, weight=1)
        self._history_tab.grid_rowconfigure(1, weight=1)

        filter_card = self._create_card(self._history_tab)
        filter_card.grid(row=0, column=0, sticky="ew", pady=(SPACING["sm"], SPACING["sm"]))

        controls = tk.Frame(filter_card, bg=COLORS["bg_card"])
        controls.pack(fill="x")

        ttk.Label(controls, text="Student:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._hist_student_combo = ttk.Combobox(
            controls,
            textvariable=self._hist_student_var,
            state="readonly",
            width=24,
            style="App.TCombobox",
        )
        self._hist_student_combo.pack(side="left", padx=(0, SPACING["sm"]))

        ttk.Label(controls, text="Subject:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._hist_subject_combo = ttk.Combobox(
            controls,
            textvariable=self._hist_subject_var,
            state="readonly",
            width=26,
            style="App.TCombobox",
        )
        self._hist_subject_combo.pack(side="left", padx=(0, SPACING["sm"]))

        ttk.Label(controls, text="From:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        ttk.Entry(
            controls,
            textvariable=self._hist_start_var,
            width=12,
            style="App.TEntry",
        ).pack(side="left", padx=(0, SPACING["sm"]))

        ttk.Label(controls, text="To:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        ttk.Entry(
            controls,
            textvariable=self._hist_end_var,
            width=12,
            style="App.TEntry",
        ).pack(side="left", padx=(0, SPACING["sm"]))

        StyledButton(
            controls,
            text="Filter",
            variant="primary",
            command=self.apply_history_filter,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            controls,
            text="Reset",
            variant="secondary",
            command=self.reset_history_filter,
        ).pack(side="left")

        ttk.Label(
            controls,
            textvariable=self._hist_count_var,
            style="CardMuted.TLabel",
        ).pack(side="right")

        table_card = self._create_card(self._history_tab)
        table_card.grid(row=1, column=0, sticky="nsew")
        table_card.grid_rowconfigure(0, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        self.history_table = DataTable(
            table_card,
            columns=(
                TableColumn("id", "ID", width=55, anchor="center", stretch=False),
                TableColumn("attendance_date", "Date", width=105, anchor="center"),
                TableColumn("roll_number", "Roll No", width=110, anchor="w"),
                TableColumn("student_name", "Student Name", width=170, anchor="w"),
                TableColumn("subject_code", "Code", width=85, anchor="w"),
                TableColumn("subject_name", "Subject", width=180, anchor="w"),
                TableColumn("status", "Status", width=85, anchor="center"),
                TableColumn("remarks", "Remarks", width=170, anchor="w"),
            ),
            height=13,
            empty_message="No attendance records found for the selected filters.",
        )
        self.history_table.grid(row=0, column=0, sticky="nsew")

    def apply_history_filter(self) -> None:
        """Load attendance records filtered by student, subject, and date range."""
        student = self._student_by_label.get(self._hist_student_var.get())
        subject = self._subject_by_label.get(self._hist_subject_var.get())

        try:
            records = self._attendance_service.get_attendance_by_date_range(
                start_date=self._hist_start_var.get(),
                end_date=self._hist_end_var.get(),
                student_id=student.id if student else None,
                subject_id=subject.id if subject else None,
            )
        except ValidationError as exc:
            messagebox.showerror("Invalid Date Filter", str(exc))
            return
        except AppError as exc:
            logger.exception("Failed to load attendance history: %s", exc)
            messagebox.showerror("History Load Error", str(exc))
            return

        students_by_id = {s.id: s for s in self._students if s.id is not None}
        subjects_by_id = {sub.id: sub for sub in self._subjects if sub.id is not None}

        rows: list[dict[str, object]] = []
        for rec in records:
            stud = students_by_id.get(rec.student_id)
            subj = subjects_by_id.get(rec.subject_id)
            rows.append(
                {
                    "id": rec.id,
                    "attendance_date": rec.attendance_date,
                    "roll_number": stud.roll_number if stud else rec.student_id,
                    "student_name": stud.full_name if stud else "",
                    "subject_code": subj.subject_code if subj else rec.subject_id,
                    "subject_name": subj.subject_name if subj else "",
                    "status": rec.status,
                    "remarks": rec.remarks,
                }
            )

        self.history_table.set_rows(rows)
        suffix = "record" if len(rows) == 1 else "records"
        self._hist_count_var.set(f"{len(rows)} {suffix}")

    def reset_history_filter(self) -> None:
        """Reset history dropdowns and date range to the default last 30 days."""
        self._hist_student_var.set(ALL_STUDENTS_OPTION)
        self._hist_subject_var.set(ALL_SUBJECTS_OPTION)
        self._hist_start_var.set((date.today() - timedelta(days=30)).isoformat())
        self._hist_end_var.set(date.today().isoformat())
        self.apply_history_filter()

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
        """Reload subjects, students, summaries, and attendance history."""
        try:
            self._subjects = self._attendance_service.get_all_subjects()
            self._students = self._student_service.get_all_students()
        except AppError as exc:
            logger.exception("Failed to refresh attendance view lookups: %s", exc)
            messagebox.showerror("Load Error", str(exc))
            return

        self._subject_by_label = {
            f"{sub.subject_code} - {sub.subject_name} (Sem {sub.semester})": sub
            for sub in self._subjects
        }
        subject_labels = list(self._subject_by_label.keys())

        self._student_by_label = {
            f"{stud.roll_number} - {stud.full_name}": stud
            for stud in self._students
        }
        student_labels = list(self._student_by_label.keys())

        self._entry_subject_combo.configure(values=subject_labels)
        if subject_labels and self._entry_subject_var.get() not in self._subject_by_label:
            self._entry_subject_var.set(subject_labels[0])

        self._summary_subject_combo.configure(values=subject_labels)
        if subject_labels and self._summary_subject_var.get() not in self._subject_by_label:
            self._summary_subject_var.set(subject_labels[0])

        self._summary_student_combo.configure(values=student_labels)
        if student_labels and self._summary_student_var.get() not in self._student_by_label:
            self._summary_student_var.set(student_labels[0])
        elif not student_labels:
            self._summary_student_var.set("")

        self._hist_subject_combo.configure(values=[ALL_SUBJECTS_OPTION, *subject_labels])
        if self._hist_subject_var.get() not in (ALL_SUBJECTS_OPTION, *subject_labels):
            self._hist_subject_var.set(ALL_SUBJECTS_OPTION)

        self._hist_student_combo.configure(values=[ALL_STUDENTS_OPTION, *student_labels])
        if self._hist_student_var.get() not in (ALL_STUDENTS_OPTION, *student_labels):
            self._hist_student_var.set(ALL_STUDENTS_OPTION)

        if not self._loaded_students:
            self._render_roster_empty("Select a subject and date, then click 'Load Students'.")

        self._refresh_summaries()
        self.apply_history_filter()
