"""Academic Marks Management view: marks entry, CRUD, SGPA/CGPA, and risk summary."""

import tkinter as tk
from tkinter import messagebox, ttk

from src.config import ACADEMIC_WARNING_THRESHOLD, COLORS, EXAM_TYPES, FONTS, SEMESTERS
from src.models.entities import MarkRecord, Student, Subject
from src.services.academic_service import AcademicService
from src.services.student_service import StudentService
from src.ui.theme import DIMENSIONS, SPACING
from src.ui.widgets.data_table import DataTable, TableColumn
from src.ui.widgets.form_controls import FormField, StyledButton
from src.ui.widgets.stat_card import StatCard
from src.utils.exceptions import AppError, DuplicateRecordError, ValidationError
from src.utils.logger import setup_logger

logger = setup_logger("sms.ui.marks")


class MarksView(tk.Frame):
    """Workspace for recording/editing marks and reviewing GPA and academic risk."""

    def __init__(
        self,
        parent: tk.Misc,
        academic_service: AcademicService,
        student_service: StudentService,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg_main"])
        self._academic_service = academic_service
        self._student_service = student_service

        self._students: list[Student] = []
        self._student_by_label: dict[str, Student] = {}
        self._all_subjects: list[Subject] = []
        self._subject_by_label: dict[str, Subject] = {}

        self._marks_by_id: dict[int, MarkRecord] = {}
        self._selected_mark_id: int | None = None
        self._editing_mark_id: int | None = None

        self._entry_banner_var = tk.StringVar(
            value="Select a student, compatible subject, exam type, and marks."
        )
        self._marks_count_var = tk.StringVar(value="0 mark entries")
        self._show_all_var = tk.BooleanVar(value=False)

        self._summary_student_var = tk.StringVar()
        self._summary_sem_var = tk.StringVar(value="1")
        self._summary_subtitle_var = tk.StringVar(value="Select a student to view academic summary.")

        self._build_layout()
        self.refresh()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._notebook = ttk.Notebook(self)
        self._notebook.grid(row=0, column=0, sticky="nsew")

        self._entry_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])
        self._summary_tab = tk.Frame(self._notebook, bg=COLORS["bg_main"])

        self._notebook.add(self._entry_tab, text="  Marks Entry & Records  ")
        self._notebook.add(self._summary_tab, text="  Academic Summary & GPA  ")

        self._build_entry_tab()
        self._build_summary_tab()

    # ------------------------------------------------------------------
    # Tab 1: Marks Entry & Recorded Marks
    # ------------------------------------------------------------------
    def _build_entry_tab(self) -> None:
        self._entry_tab.grid_columnconfigure(0, weight=1)
        self._entry_tab.grid_rowconfigure(1, weight=1)

        form_card = self._create_card(self._entry_tab)
        form_card.grid(row=0, column=0, sticky="ew", pady=(SPACING["sm"], SPACING["md"]))
        form_card.grid_columnconfigure(0, weight=1)

        ttk.Label(form_card, text="Record / Update Academic Marks", style="CardHeading.TLabel").grid(
            row=0, column=0, sticky="w"
        )

        self._entry_banner = tk.Frame(
            form_card,
            bg="#EFF6FF",
            highlightbackground="#BFDBFE",
            highlightthickness=1,
        )
        self._entry_banner.grid(row=1, column=0, sticky="ew", pady=(SPACING["xs"], SPACING["sm"]))
        self._entry_banner_label = tk.Label(
            self._entry_banner,
            textvariable=self._entry_banner_var,
            bg="#EFF6FF",
            fg="#1E3A8A",
            font=FONTS["small"],
            anchor="w",
            padx=SPACING["sm"],
            pady=SPACING["xs"],
        )
        self._entry_banner_label.pack(fill="x")

        fields_grid = tk.Frame(form_card, bg=COLORS["bg_card"])
        fields_grid.grid(row=2, column=0, sticky="ew")
        for col_idx in range(5):
            fields_grid.grid_columnconfigure(col_idx, weight=1 if col_idx < 2 else 0, minsize=120)

        self._student_field = FormField(fields_grid, "Student *", values=(), readonly=True)
        self._subject_field = FormField(fields_grid, "Subject (Compatible) *", values=(), readonly=True)
        self._exam_field = FormField(fields_grid, "Exam Type *", values=EXAM_TYPES, readonly=True)
        self._obtained_field = FormField(fields_grid, "Marks Obtained *")
        self._max_field = FormField(fields_grid, "Max Marks *")

        self._exam_field.set_value(EXAM_TYPES[0])
        self._max_field.set_value("100")

        self._student_field.grid(row=0, column=0, sticky="ew", padx=(0, SPACING["sm"]))
        self._subject_field.grid(row=0, column=1, sticky="ew", padx=(0, SPACING["sm"]))
        self._exam_field.grid(row=0, column=2, sticky="ew", padx=(0, SPACING["sm"]))
        self._obtained_field.grid(row=0, column=3, sticky="ew", padx=(0, SPACING["sm"]))
        self._max_field.grid(row=0, column=4, sticky="ew")

        self._student_field.input_widget.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._on_entry_student_changed(),
        )

        btn_row = tk.Frame(form_card, bg=COLORS["bg_card"])
        btn_row.grid(row=3, column=0, sticky="ew", pady=(SPACING["xs"], 0))

        self._save_btn = StyledButton(
            btn_row,
            text="Save Marks",
            variant="primary",
            command=self.save_marks,
        )
        self._save_btn.pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            btn_row,
            text="Clear / Reset",
            variant="secondary",
            command=self.clear_form,
        ).pack(side="left")

        # Bottom Table Card
        table_card = self._create_card(self._entry_tab)
        table_card.grid(row=1, column=0, sticky="nsew")
        table_card.grid_rowconfigure(1, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        table_bar = tk.Frame(table_card, bg=COLORS["bg_card"])
        table_bar.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["sm"]))

        ttk.Label(table_bar, text="Recorded Marks", style="CardHeading.TLabel").pack(side="left")

        ttk.Checkbutton(
            table_bar,
            text="Show all students",
            variable=self._show_all_var,
            command=self._load_marks_table,
        ).pack(side="left", padx=(SPACING["md"], 0))

        right_actions = tk.Frame(table_bar, bg=COLORS["bg_card"])
        right_actions.pack(side="right")

        ttk.Label(
            right_actions,
            textvariable=self._marks_count_var,
            style="CardMuted.TLabel",
        ).pack(side="left", padx=(0, SPACING["md"]))

        StyledButton(
            right_actions,
            text="Edit Selected",
            variant="secondary",
            command=self.start_edit_selected,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            right_actions,
            text="Delete Selected",
            variant="danger",
            command=self.delete_selected_mark,
        ).pack(side="left")

        self.marks_table = DataTable(
            table_card,
            columns=(
                TableColumn("id", "ID", width=50, anchor="center", stretch=False),
                TableColumn("roll_number", "Roll No", width=105, anchor="w"),
                TableColumn("student_name", "Student", width=155, anchor="w"),
                TableColumn("subject_code", "Code", width=80, anchor="w"),
                TableColumn("subject_name", "Subject", width=170, anchor="w"),
                TableColumn("exam_type", "Exam Type", width=110, anchor="center"),
                TableColumn("marks_obtained", "Obtained", width=80, anchor="center"),
                TableColumn("max_marks", "Max", width=70, anchor="center"),
                TableColumn("percentage", "%", width=70, anchor="center"),
            ),
            height=11,
            empty_message="No marks recorded yet.",
            on_select=self._on_mark_row_select,
        )
        self.marks_table.grid(row=1, column=0, sticky="nsew")
        self.marks_table.tree.bind("<Double-1>", lambda _e: self.start_edit_selected())

    def _set_entry_banner(self, message: str, tone: str = "info") -> None:
        palettes = {
            "info": ("#EFF6FF", "#BFDBFE", "#1E3A8A"),
            "warning": ("#FFFBEB", "#FDE68A", "#92400E"),
            "success": ("#F0FDF4", "#BBF7D0", "#166534"),
            "error": ("#FEF2F2", "#FECACA", COLORS["danger"]),
        }
        bg, border, fg = palettes.get(tone, palettes["info"])
        self._entry_banner_var.set(message)
        self._entry_banner.configure(bg=bg, highlightbackground=border)
        self._entry_banner_label.configure(bg=bg, fg=fg)

    def _clear_field_errors(self) -> None:
        for field in (
            self._student_field,
            self._subject_field,
            self._exam_field,
            self._obtained_field,
            self._max_field,
        ):
            field.set_error("")

    def _on_entry_student_changed(self) -> None:
        self._refresh_compatible_subjects()
        student = self._student_by_label.get(self._student_field.get_value())
        if student is not None:
            student_label = self._student_field.get_value()
            if student_label in self._student_by_label:
                self._summary_student_var.set(student_label)
                self._summary_sem_var.set(str(student.semester))
                self._refresh_student_summary()
        self._load_marks_table()

    def _refresh_compatible_subjects(self) -> None:
        student = self._student_by_label.get(self._student_field.get_value())
        if student is None or student.id is None:
            self._subject_by_label = {}
            self._subject_field.input_widget.configure(values=[])
            self._subject_field.set_value("")
            return

        try:
            compatible = self._academic_service.get_compatible_subjects(student.id)
        except AppError as exc:
            logger.exception("Failed to load compatible subjects: %s", exc)
            compatible = []

        self._subject_by_label = {
            f"{sub.subject_code} - {sub.subject_name} (Sem {sub.semester}, {sub.credits}cr)": sub
            for sub in compatible
        }
        labels = list(self._subject_by_label.keys())
        self._subject_field.input_widget.configure(values=labels)
        if labels and self._subject_field.get_value() not in self._subject_by_label:
            self._subject_field.set_value(labels[0])
        elif not labels:
            self._subject_field.set_value("")

    def _on_mark_row_select(self, values: tuple[object, ...]) -> None:
        if not values:
            self._selected_mark_id = None
            return
        try:
            self._selected_mark_id = int(values[0])
        except (TypeError, ValueError):
            self._selected_mark_id = None

    def save_marks(self) -> bool:
        """Validate selections and save or update marks through AcademicService."""
        self._clear_field_errors()

        student = self._student_by_label.get(self._student_field.get_value())
        if student is None or student.id is None:
            msg = "Please select a registered student."
            self._student_field.set_error(msg)
            self._set_entry_banner(msg, tone="error")
            return False

        subject = self._subject_by_label.get(self._subject_field.get_value())
        if subject is None or subject.id is None:
            msg = "Please select a compatible subject for this student."
            self._subject_field.set_error(msg)
            self._set_entry_banner(msg, tone="error")
            return False

        if subject.semester > student.semester:
            msg = (
                f"Subject {subject.subject_code} (Semester {subject.semester}) is not compatible "
                f"with {student.full_name} (Semester {student.semester})."
            )
            self._subject_field.set_error("Incompatible semester")
            self._set_entry_banner(msg, tone="error")
            return False

        exam_type = self._exam_field.get_value()
        marks_obtained = self._obtained_field.get_value()
        max_marks = self._max_field.get_value()

        try:
            if self._editing_mark_id is not None:
                self._academic_service.update_marks(
                    mark_id=self._editing_mark_id,
                    student_id=student.id,
                    subject_id=subject.id,
                    exam_type=exam_type,
                    marks_obtained=marks_obtained,
                    max_marks=max_marks,
                )
                action_msg = (
                    f"Updated marks for {student.roll_number} in {subject.subject_code} ({exam_type})."
                )
            else:
                self._academic_service.record_marks(
                    student_id=student.id,
                    subject_id=subject.id,
                    exam_type=exam_type,
                    marks_obtained=marks_obtained,
                    max_marks=max_marks,
                )
                action_msg = (
                    f"Saved marks for {student.roll_number} in {subject.subject_code} ({exam_type})."
                )
        except ValidationError as exc:
            self._set_entry_banner(str(exc), tone="error")
            field_map = {
                "exam_type": self._exam_field,
                "marks_obtained": self._obtained_field,
                "max_marks": self._max_field,
            }
            if exc.field in field_map:
                field_map[exc.field].set_error(str(exc))
            return False
        except DuplicateRecordError:
            msg = (
                f"Marks already exist for {student.roll_number}, {subject.subject_code} ({exam_type}). "
                "Select the existing entry below and click 'Edit Selected' to update it."
            )
            self._set_entry_banner(msg, tone="error")
            self._exam_field.set_error("Duplicate entry")
            return False
        except AppError as exc:
            logger.exception("Marks save failed: %s", exc)
            self._set_entry_banner(str(exc), tone="error")
            messagebox.showerror("Marks Error", str(exc))
            return False

        self.clear_form(keep_banner=True)
        self._set_entry_banner(action_msg, tone="success")
        self._load_marks_table()
        self._refresh_student_summary()
        self._refresh_academic_risk_table()
        return True

    def start_edit_selected(self) -> bool:
        """Prefill the marks form with the currently selected table entry."""
        if self._selected_mark_id is None or self._selected_mark_id not in self._marks_by_id:
            messagebox.showinfo(
                "No Entry Selected",
                "Please select a mark record from the table before clicking Edit.",
            )
            return False

        record = self._marks_by_id[self._selected_mark_id]
        self._clear_field_errors()

        student_label = next(
            (lbl for lbl, stud in self._student_by_label.items() if stud.id == record.student_id),
            None,
        )
        if student_label is not None:
            self._student_field.set_value(student_label)
            self._refresh_compatible_subjects()

        subject_label = next(
            (lbl for lbl, sub in self._subject_by_label.items() if sub.id == record.subject_id),
            None,
        )
        if subject_label is None:
            subject_obj = next((s for s in self._all_subjects if s.id == record.subject_id), None)
            if subject_obj is not None:
                subject_label = (
                    f"{subject_obj.subject_code} - {subject_obj.subject_name} "
                    f"(Sem {subject_obj.semester}, {subject_obj.credits}cr)"
                )
                self._subject_by_label[subject_label] = subject_obj
                self._subject_field.input_widget.configure(
                    values=list(self._subject_by_label.keys())
                )

        if subject_label is not None:
            self._subject_field.set_value(subject_label)

        self._exam_field.set_value(record.exam_type)
        self._obtained_field.set_value(f"{record.marks_obtained:g}")
        self._max_field.set_value(f"{record.max_marks:g}")

        self._editing_mark_id = record.id
        self._save_btn.configure(text="Update Marks")
        self._set_entry_banner(
            f"Editing mark record #{record.id}. Click 'Update Marks' to save or 'Clear / Reset' to cancel.",
            tone="warning",
        )
        return True

    def delete_selected_mark(self, confirm: bool | None = None) -> bool:
        """Delete the selected mark entry after confirmation."""
        if self._selected_mark_id is None or self._selected_mark_id not in self._marks_by_id:
            messagebox.showinfo(
                "No Entry Selected",
                "Please select a mark record from the table before clicking Delete.",
            )
            return False

        record = self._marks_by_id[self._selected_mark_id]
        if confirm is None:
            proceed = messagebox.askyesno(
                "Confirm Mark Deletion",
                f"Delete mark record #{record.id} ({record.exam_type}: {record.marks_obtained:g}/{record.max_marks:g})?",
                icon="warning",
            )
        else:
            proceed = confirm

        if not proceed:
            return False

        try:
            self._academic_service.delete_marks(record.id)
        except AppError as exc:
            logger.exception("Failed to delete mark %s: %s", record.id, exc)
            messagebox.showerror("Delete Error", str(exc))
            return False

        if self._editing_mark_id == record.id:
            self.clear_form(keep_banner=True)
        self._selected_mark_id = None
        self._set_entry_banner(f"Deleted mark record #{record.id}.", tone="info")
        self._load_marks_table()
        self._refresh_student_summary()
        self._refresh_academic_risk_table()
        return True

    def clear_form(self, keep_banner: bool = False) -> None:
        """Clear input fields and exit edit mode."""
        self._clear_field_errors()
        self._editing_mark_id = None
        self._save_btn.configure(text="Save Marks")
        self._exam_field.set_value(EXAM_TYPES[0])
        self._obtained_field.set_value("")
        self._max_field.set_value("100")
        if not keep_banner:
            self._set_entry_banner(
                "Select a student, compatible subject, exam type, and marks.",
                tone="info",
            )

    def _load_marks_table(self) -> None:
        students_by_id = {s.id: s for s in self._students if s.id is not None}
        subjects_by_id = {sub.id: sub for sub in self._all_subjects if sub.id is not None}

        records: list[MarkRecord] = []
        try:
            if self._show_all_var.get():
                for student in self._students:
                    if student.id is not None:
                        records.extend(self._academic_service.get_student_marks(student.id))
            else:
                selected = self._student_by_label.get(self._student_field.get_value())
                if selected is not None and selected.id is not None:
                    records = self._academic_service.get_student_marks(selected.id)
        except AppError as exc:
            logger.exception("Failed to load marks table: %s", exc)
            messagebox.showerror("Marks Load Error", str(exc))
            return

        self._marks_by_id = {m.id: m for m in records if m.id is not None}
        if self._selected_mark_id not in self._marks_by_id:
            self._selected_mark_id = None

        rows: list[dict[str, object]] = []
        for mark in records:
            stud = students_by_id.get(mark.student_id)
            subj = subjects_by_id.get(mark.subject_id)
            rows.append(
                {
                    "id": mark.id,
                    "roll_number": stud.roll_number if stud else mark.student_id,
                    "student_name": stud.full_name if stud else "",
                    "subject_code": subj.subject_code if subj else mark.subject_id,
                    "subject_name": subj.subject_name if subj else "",
                    "exam_type": mark.exam_type,
                    "marks_obtained": f"{mark.marks_obtained:g}",
                    "max_marks": f"{mark.max_marks:g}",
                    "percentage": f"{mark.percentage:.1f}%",
                }
            )

        self.marks_table.set_rows(rows)
        suffix = "mark entry" if len(rows) == 1 else "mark entries"
        self._marks_count_var.set(f"{len(rows)} {suffix}")

    # ------------------------------------------------------------------
    # Tab 2: Academic Summary & GPA
    # ------------------------------------------------------------------
    def _build_summary_tab(self) -> None:
        self._summary_tab.grid_columnconfigure(0, weight=1)
        self._summary_tab.grid_rowconfigure(2, weight=1)

        # Selector Bar
        selector_card = self._create_card(self._summary_tab)
        selector_card.grid(row=0, column=0, sticky="ew", pady=(SPACING["sm"], SPACING["md"]))

        bar = tk.Frame(selector_card, bg=COLORS["bg_card"])
        bar.pack(fill="x")

        ttk.Label(bar, text="Student:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._summary_student_combo = ttk.Combobox(
            bar,
            textvariable=self._summary_student_var,
            state="readonly",
            width=32,
            style="App.TCombobox",
        )
        self._summary_student_combo.pack(side="left", padx=(0, SPACING["md"]))
        self._summary_student_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._on_summary_student_changed(),
        )

        ttk.Label(bar, text="SGPA Semester:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._summary_sem_combo = ttk.Combobox(
            bar,
            textvariable=self._summary_sem_var,
            values=[str(s) for s in SEMESTERS],
            state="readonly",
            width=8,
            style="App.TCombobox",
        )
        self._summary_sem_combo.pack(side="left", padx=(0, SPACING["md"]))
        self._summary_sem_combo.bind(
            "<<ComboboxSelected>>",
            lambda _e: self._refresh_student_summary(),
        )

        ttk.Label(
            bar,
            textvariable=self._summary_subtitle_var,
            style="CardMuted.TLabel",
        ).pack(side="right")

        # KPI Cards Row
        kpi_row = tk.Frame(self._summary_tab, bg=COLORS["bg_main"])
        kpi_row.grid(row=1, column=0, sticky="ew", pady=(0, SPACING["md"]))
        for idx in range(4):
            kpi_row.grid_columnconfigure(idx, weight=1, uniform="marks_kpi")

        self._kpi_overall = StatCard(kpi_row, "OVERALL SCORE", "N/A", "No marks recorded")
        self._kpi_sgpa = StatCard(kpi_row, "SEMESTER GPA (SGPA)", "N/A", "Selected semester")
        self._kpi_cgpa = StatCard(kpi_row, "CUMULATIVE CGPA", "N/A", "0 credits attempted")
        self._kpi_risk = StatCard(kpi_row, "ACADEMIC RISK", "No Data", "0 failed subject(s)")

        self._kpi_overall.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["sm"]))
        self._kpi_sgpa.grid(row=0, column=1, sticky="nsew", padx=SPACING["sm"])
        self._kpi_cgpa.grid(row=0, column=2, sticky="nsew", padx=SPACING["sm"])
        self._kpi_risk.grid(row=0, column=3, sticky="nsew", padx=(SPACING["sm"], 0))

        # Tables Grid (Subject-wise Performance | Failed & Academic Risk)
        tables_grid = tk.Frame(self._summary_tab, bg=COLORS["bg_main"])
        tables_grid.grid(row=2, column=0, sticky="nsew")
        tables_grid.grid_columnconfigure(0, weight=3)
        tables_grid.grid_columnconfigure(1, weight=2)
        tables_grid.grid_rowconfigure(0, weight=1)

        subj_card = self._create_card(tables_grid)
        subj_card.grid(row=0, column=0, sticky="nsew", padx=(0, SPACING["md"]))
        subj_card.grid_rowconfigure(1, weight=1)
        subj_card.grid_columnconfigure(0, weight=1)

        ttk.Label(
            subj_card,
            text="Subject-Wise Academic Performance",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, SPACING["sm"]))

        self.subject_perf_table = DataTable(
            subj_card,
            columns=(
                TableColumn("subject_code", "Code", width=75, anchor="w"),
                TableColumn("subject_name", "Subject", width=165, anchor="w"),
                TableColumn("semester", "Sem", width=50, anchor="center"),
                TableColumn("credits", "Cr", width=45, anchor="center"),
                TableColumn("score_ratio", "Marks", width=95, anchor="center"),
                TableColumn("percentage", "%", width=65, anchor="center"),
                TableColumn("letter_grade", "Grade", width=60, anchor="center"),
                TableColumn("grade_points", "GP", width=55, anchor="center"),
                TableColumn("status", "Status", width=65, anchor="center"),
            ),
            height=9,
            empty_message="No subject performance records yet.",
        )
        self.subject_perf_table.grid(row=1, column=0, sticky="nsew")

        right_col = tk.Frame(tables_grid, bg=COLORS["bg_main"])
        right_col.grid(row=0, column=1, sticky="nsew")
        right_col.grid_columnconfigure(0, weight=1)
        right_col.grid_rowconfigure(0, weight=1)
        right_col.grid_rowconfigure(1, weight=1)

        failed_card = self._create_card(right_col)
        failed_card.grid(row=0, column=0, sticky="nsew", pady=(0, SPACING["md"]))
        failed_card.grid_rowconfigure(1, weight=1)
        failed_card.grid_columnconfigure(0, weight=1)

        ttk.Label(
            failed_card,
            text="Failed Subjects (Selected Student)",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, SPACING["xs"]))

        self.failed_table = DataTable(
            failed_card,
            columns=(
                TableColumn("subject_code", "Code", width=80, anchor="w"),
                TableColumn("subject_name", "Subject", width=155, anchor="w"),
                TableColumn("percentage", "%", width=65, anchor="center"),
            ),
            height=4,
            empty_message="No failed subjects.",
        )
        self.failed_table.grid(row=1, column=0, sticky="nsew")

        risk_card = self._create_card(right_col)
        risk_card.grid(row=1, column=0, sticky="nsew")
        risk_card.grid_rowconfigure(1, weight=1)
        risk_card.grid_columnconfigure(0, weight=1)

        ttk.Label(
            risk_card,
            text=f"Students at Academic Risk (< {ACADEMIC_WARNING_THRESHOLD:.0f}%)",
            style="CardHeading.TLabel",
        ).grid(row=0, column=0, sticky="w", pady=(0, SPACING["xs"]))

        self.academic_risk_table = DataTable(
            risk_card,
            columns=(
                TableColumn("roll_number", "Roll No", width=95, anchor="w"),
                TableColumn("full_name", "Student", width=125, anchor="w"),
                TableColumn("overall_percentage", "Score %", width=70, anchor="center"),
                TableColumn("risk_level", "Risk", width=75, anchor="center"),
            ),
            height=4,
            empty_message="No students currently flagged for academic risk.",
        )
        self.academic_risk_table.grid(row=1, column=0, sticky="nsew")

    def _on_summary_student_changed(self) -> None:
        student = self._student_by_label.get(self._summary_student_var.get())
        if student is not None:
            self._summary_sem_var.set(str(student.semester))
        self._refresh_student_summary()

    def _refresh_student_summary(self) -> None:
        student = self._student_by_label.get(self._summary_student_var.get())
        if student is None or student.id is None:
            self._summary_subtitle_var.set("No students registered yet.")
            self._kpi_overall.set_value("N/A", "No marks recorded", COLORS["text_muted"])
            self._kpi_sgpa.set_value("N/A", "Selected semester", COLORS["text_muted"])
            self._kpi_cgpa.set_value("N/A", "0 credits attempted", COLORS["text_muted"])
            self._kpi_risk.set_value("No Data", "0 failed subject(s)", COLORS["text_muted"])
            self.subject_perf_table.set_rows([])
            self.failed_table.set_rows([])
            return

        try:
            selected_sem = int(self._summary_sem_var.get())
            summary = self._academic_service.get_student_academic_summary(student.id)
            sgpa = self._academic_service.calculate_semester_gpa(student.id, selected_sem)
            sem_subjects = self._academic_service.get_subject_wise_performance(
                student.id, semester=selected_sem
            )
        except AppError as exc:
            logger.exception("Failed to compute student academic summary: %s", exc)
            messagebox.showerror("Academic Summary Error", str(exc))
            return

        self._summary_subtitle_var.set(
            f"{student.department} | Current Semester: {student.semester}"
        )

        subject_count = int(summary["subject_count"])
        if subject_count > 0:
            self._kpi_overall.set_value(
                f"{float(summary['overall_percentage']):.1f}%",
                f"Grade {summary['overall_grade']} ({summary['overall_remark']})",
                COLORS["accent"],
            )
            self._kpi_cgpa.set_value(
                f"{float(summary['cgpa']):.2f}",
                f"{summary['attempted_credits']} credits attempted",
                COLORS["accent"],
            )
        else:
            self._kpi_overall.set_value("N/A", "No marks recorded", COLORS["text_muted"])
            self._kpi_cgpa.set_value("N/A", "0 credits attempted", COLORS["text_muted"])

        if sem_subjects:
            self._kpi_sgpa.set_value(
                f"{sgpa:.2f}",
                f"Semester {selected_sem} ({len(sem_subjects)} subject(s))",
                COLORS["accent"],
            )
        else:
            self._kpi_sgpa.set_value(
                "N/A",
                f"No marks in Semester {selected_sem}",
                COLORS["text_muted"],
            )

        risk_level = str(summary["risk_level"])
        failed_count = int(summary["failed_subject_count"])
        risk_colors = {
            "Good": COLORS["success"],
            "Warning": COLORS["warning"],
            "Critical": COLORS["danger"],
            "No Data": COLORS["text_muted"],
        }
        self._kpi_risk.set_value(
            risk_level,
            f"{failed_count} failed subject(s)",
            risk_colors.get(risk_level, COLORS["text_muted"]),
        )

        subj_rows = summary["subject_summaries"]  # type: ignore[assignment]
        self.subject_perf_table.set_rows(
            [
                {
                    "subject_code": item["subject_code"],
                    "subject_name": item["subject_name"],
                    "semester": f"Sem {item['semester']}",
                    "credits": item["credits"],
                    "score_ratio": f"{float(item['total_obtained']):g} / {float(item['total_max']):g}",
                    "percentage": f"{float(item['percentage']):.1f}%",
                    "letter_grade": item["letter_grade"],
                    "grade_points": f"{float(item['grade_points']):.1f}",
                    "status": "Pass" if item["passed"] else "Fail",
                }
                for item in subj_rows
            ]
        )

        failed_rows = summary["failed_subjects"]  # type: ignore[assignment]
        self.failed_table.set_rows(
            [
                {
                    "subject_code": item["subject_code"],
                    "subject_name": item["subject_name"],
                    "percentage": f"{float(item['percentage']):.1f}%",
                }
                for item in failed_rows
            ]
        )

    def _refresh_academic_risk_table(self) -> None:
        try:
            flagged = self._academic_service.get_students_at_academic_risk()
        except AppError as exc:
            logger.exception("Failed to load academic risk table: %s", exc)
            return

        self.academic_risk_table.set_rows(
            [
                {
                    "roll_number": item["student"].roll_number,
                    "full_name": item["student"].full_name,
                    "overall_percentage": f"{float(item['overall_percentage']):.1f}%",
                    "risk_level": item["risk_level"],
                }
                for item in flagged
            ]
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
        """Reload students, subjects, recorded marks, and academic summaries."""
        try:
            self._students = self._student_service.get_all_students()
            self._all_subjects = self._academic_service.get_all_subjects()
        except AppError as exc:
            logger.exception("Failed to refresh marks view lookups: %s", exc)
            messagebox.showerror("Load Error", str(exc))
            return

        self._student_by_label = {
            f"{s.roll_number} - {s.full_name} (Sem {s.semester})": s
            for s in self._students
        }
        student_labels = list(self._student_by_label.keys())

        self._student_field.input_widget.configure(values=student_labels)
        if student_labels and self._student_field.get_value() not in self._student_by_label:
            self._student_field.set_value(student_labels[0])
        elif not student_labels:
            self._student_field.set_value("")

        self._summary_student_combo.configure(values=student_labels)
        if student_labels and self._summary_student_var.get() not in self._student_by_label:
            self._summary_student_var.set(student_labels[0])
            first_stud = self._student_by_label[student_labels[0]]
            self._summary_sem_var.set(str(first_stud.semester))
        elif not student_labels:
            self._summary_student_var.set("")

        self._refresh_compatible_subjects()
        self._load_marks_table()
        self._refresh_student_summary()
        self._refresh_academic_risk_table()
