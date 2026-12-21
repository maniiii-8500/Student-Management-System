"""Student Management view: registration, directory, search, filter, update, and deletion."""

from collections.abc import Callable
import tkinter as tk
from tkinter import messagebox, ttk

from src.config import COLORS, DEPARTMENTS, FONTS, GENDERS, SEMESTERS
from src.models.entities import Student
from src.services.student_service import StudentService
from src.ui.theme import DIMENSIONS, SPACING
from src.ui.widgets.data_table import DataTable, TableColumn
from src.ui.widgets.form_controls import FormField, StyledButton
from src.utils.exceptions import AppError, DuplicateRecordError, ValidationError
from src.utils.logger import setup_logger

logger = setup_logger("sms.ui.students")

ALL_DEPARTMENTS_OPTION = "All Departments"
ALL_SEMESTERS_OPTION = "All Semesters"


class StudentFormDialog(tk.Toplevel):
    """Modal registration / edit dialog for creating or updating a student."""

    def __init__(
        self,
        parent: tk.Misc,
        student_service: StudentService,
        on_success: Callable[[], None],
        student: Student | None = None,
    ) -> None:
        super().__init__(parent)
        self._student_service = student_service
        self._on_success = on_success
        self._student = student
        self._is_edit = student is not None

        self.title("Edit Student Details" if self._is_edit else "Register New Student")
        self.configure(bg=COLORS["bg_card"])
        self.resizable(False, False)
        self.transient(parent.winfo_toplevel())
        self.grab_set()

        self._fields: dict[str, FormField] = {}
        self._form_error_var = tk.StringVar(value="")

        self._build_ui()
        if self._student is not None:
            self._prefill(self._student)

        self.protocol("WM_DELETE_WINDOW", self.destroy)
        self._center_over_parent(parent.winfo_toplevel())

    def _center_over_parent(self, parent_window: tk.Misc) -> None:
        self.update_idletasks()
        width = self.winfo_reqwidth()
        height = self.winfo_reqheight()
        x = parent_window.winfo_rootx() + max((parent_window.winfo_width() - width) // 2, 0)
        y = parent_window.winfo_rooty() + max((parent_window.winfo_height() - height) // 2, 0)
        self.geometry(f"+{x}+{y}")

    def _build_ui(self) -> None:
        container = tk.Frame(
            self,
            bg=COLORS["bg_card"],
            padx=SPACING["lg"],
            pady=SPACING["lg"],
        )
        container.pack(fill="both", expand=True)

        heading_text = (
            f"Edit Student ({self._student.roll_number})"
            if self._is_edit and self._student is not None
            else "Student Registration"
        )
        ttk.Label(container, text=heading_text, style="CardHeading.TLabel").pack(anchor="w")
        ttk.Label(
            container,
            text="All fields are required. Dates must use YYYY-MM-DD format.",
            style="CardMuted.TLabel",
        ).pack(anchor="w", pady=(2, SPACING["md"]))

        self._banner_label = tk.Label(
            container,
            textvariable=self._form_error_var,
            bg="#FEF2F2",
            fg=COLORS["danger"],
            font=FONTS["small"],
            anchor="w",
            justify="left",
            wraplength=520,
            padx=SPACING["sm"],
            pady=SPACING["xs"],
        )

        grid_frame = tk.Frame(container, bg=COLORS["bg_card"])
        grid_frame.pack(fill="both", expand=True)
        grid_frame.grid_columnconfigure(0, weight=1, minsize=250)
        grid_frame.grid_columnconfigure(1, weight=1, minsize=250)

        self._fields["roll_number"] = FormField(grid_frame, "Roll Number *")
        self._fields["full_name"] = FormField(grid_frame, "Full Name *")
        self._fields["email"] = FormField(grid_frame, "Email Address *")
        self._fields["phone"] = FormField(grid_frame, "Phone Number *")
        self._fields["department"] = FormField(
            grid_frame,
            "Department *",
            values=DEPARTMENTS,
            readonly=True,
        )
        self._fields["semester"] = FormField(
            grid_frame,
            "Semester *",
            values=[str(s) for s in SEMESTERS],
            readonly=True,
        )
        self._fields["gender"] = FormField(
            grid_frame,
            "Gender *",
            values=GENDERS,
            readonly=True,
        )
        self._fields["date_of_birth"] = FormField(
            grid_frame,
            "Date of Birth (YYYY-MM-DD) *",
        )

        if not self._is_edit:
            self._fields["department"].set_value(DEPARTMENTS[0])
            self._fields["semester"].set_value("1")
            self._fields["gender"].set_value(GENDERS[0])

        layout_order = (
            ("roll_number", 0, 0),
            ("full_name", 0, 1),
            ("email", 1, 0),
            ("phone", 1, 1),
            ("department", 2, 0),
            ("semester", 2, 1),
            ("gender", 3, 0),
            ("date_of_birth", 3, 1),
        )
        for key, row_idx, col_idx in layout_order:
            pad_right = SPACING["md"] if col_idx == 0 else 0
            self._fields[key].grid(
                row=row_idx,
                column=col_idx,
                sticky="ew",
                padx=(0, pad_right),
                pady=(0, SPACING["sm"]),
            )

        actions = tk.Frame(container, bg=COLORS["bg_card"])
        actions.pack(fill="x", pady=(SPACING["md"], 0))

        StyledButton(
            actions,
            text="Cancel",
            variant="secondary",
            command=self.destroy,
        ).pack(side="right", padx=(SPACING["sm"], 0))

        self._save_button = StyledButton(
            actions,
            text="Save Changes" if self._is_edit else "Register Student",
            variant="primary",
            command=self.submit,
        )
        self._save_button.pack(side="right")

        self._fields["roll_number"].input_widget.focus_set()

    def _prefill(self, student: Student) -> None:
        self._fields["roll_number"].set_value(student.roll_number)
        self._fields["full_name"].set_value(student.full_name)
        self._fields["email"].set_value(student.email)
        self._fields["phone"].set_value(student.phone)
        self._fields["department"].set_value(student.department)
        self._fields["semester"].set_value(str(student.semester))
        self._fields["gender"].set_value(student.gender)
        self._fields["date_of_birth"].set_value(student.date_of_birth)

    def _clear_errors(self) -> None:
        self._form_error_var.set("")
        self._banner_label.pack_forget()
        for field in self._fields.values():
            field.set_error("")

    def _show_error(self, message: str, field_name: str | None = None) -> None:
        self._form_error_var.set(message)
        self._banner_label.pack(fill="x", pady=(0, SPACING["sm"]))
        if field_name and field_name in self._fields:
            self._fields[field_name].set_error(message)

    def submit(self) -> None:
        """Validate form values through StudentService and save the record."""
        self._clear_errors()
        payload = {
            "roll_number": self._fields["roll_number"].get_value(),
            "full_name": self._fields["full_name"].get_value(),
            "email": self._fields["email"].get_value(),
            "phone": self._fields["phone"].get_value(),
            "department": self._fields["department"].get_value(),
            "semester": self._fields["semester"].get_value(),
            "gender": self._fields["gender"].get_value(),
            "date_of_birth": self._fields["date_of_birth"].get_value(),
        }

        try:
            if self._is_edit and self._student is not None and self._student.id is not None:
                self._student_service.update_student(self._student.id, **payload)
            else:
                self._student_service.register_student(**payload)
        except ValidationError as exc:
            self._show_error(str(exc), exc.field)
            return
        except DuplicateRecordError as exc:
            msg = str(exc)
            target_field = "roll_number" if "roll number" in msg.lower() else (
                "email" if "email" in msg.lower() else None
            )
            self._show_error(msg, target_field)
            return
        except AppError as exc:
            logger.exception("Student save error: %s", exc)
            self._show_error(str(exc))
            return

        self._on_success()
        self.destroy()


class StudentsView(tk.Frame):
    """Full CRUD, search, and filter workspace for registered students."""

    def __init__(
        self,
        parent: tk.Misc,
        student_service: StudentService,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg_main"])
        self._student_service = student_service
        self._students_by_id: dict[int, Student] = {}
        self._selected_student_id: int | None = None

        self._search_var = tk.StringVar(value="")
        self._dept_var = tk.StringVar(value=ALL_DEPARTMENTS_OPTION)
        self._sem_var = tk.StringVar(value=ALL_SEMESTERS_OPTION)
        self._status_var = tk.StringVar(value="0 students")

        self._build_layout()
        self.refresh()

    def _build_layout(self) -> None:
        self.grid_columnconfigure(0, weight=1)
        self.grid_rowconfigure(1, weight=1)

        # Toolbar card: search, filters, and CRUD action buttons
        toolbar = tk.Frame(
            self,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=DIMENSIONS["card_pad_x"],
            pady=DIMENSIONS["card_pad_y"],
        )
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["md"]))
        toolbar.grid_columnconfigure(0, weight=1)

        top_bar = tk.Frame(toolbar, bg=COLORS["bg_card"])
        top_bar.grid(row=0, column=0, sticky="ew")

        # Search and filter controls (left side)
        filter_group = tk.Frame(top_bar, bg=COLORS["bg_card"])
        filter_group.pack(side="left", fill="x", expand=True)

        ttk.Label(filter_group, text="Search:", style="CardBody.TLabel").pack(
            side="left", padx=(0, SPACING["xs"])
        )
        self._search_entry = ttk.Entry(
            filter_group,
            textvariable=self._search_var,
            width=26,
            style="App.TEntry",
        )
        self._search_entry.pack(side="left", padx=(0, SPACING["sm"]))
        self._search_entry.bind("<Return>", lambda _e: self.apply_filters())

        self._dept_combo = ttk.Combobox(
            filter_group,
            textvariable=self._dept_var,
            values=(ALL_DEPARTMENTS_OPTION, *DEPARTMENTS),
            state="readonly",
            width=24,
            style="App.TCombobox",
        )
        self._dept_combo.pack(side="left", padx=(0, SPACING["sm"]))
        self._dept_combo.bind("<<ComboboxSelected>>", lambda _e: self.apply_filters())

        self._sem_combo = ttk.Combobox(
            filter_group,
            textvariable=self._sem_var,
            values=(ALL_SEMESTERS_OPTION, *[str(s) for s in SEMESTERS]),
            state="readonly",
            width=14,
            style="App.TCombobox",
        )
        self._sem_combo.pack(side="left", padx=(0, SPACING["sm"]))
        self._sem_combo.bind("<<ComboboxSelected>>", lambda _e: self.apply_filters())

        StyledButton(
            filter_group,
            text="Search",
            variant="secondary",
            command=self.apply_filters,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        StyledButton(
            filter_group,
            text="Reset",
            variant="secondary",
            command=self.reset_filters,
        ).pack(side="left")

        # CRUD action buttons (right side)
        action_group = tk.Frame(top_bar, bg=COLORS["bg_card"])
        action_group.pack(side="right")

        StyledButton(
            action_group,
            text="Add Student",
            variant="primary",
            command=self.open_add_dialog,
        ).pack(side="left", padx=(0, SPACING["xs"]))

        self._edit_btn = StyledButton(
            action_group,
            text="Edit",
            variant="secondary",
            command=self.open_edit_dialog,
        )
        self._edit_btn.pack(side="left", padx=(0, SPACING["xs"]))

        self._delete_btn = StyledButton(
            action_group,
            text="Delete",
            variant="danger",
            command=self.delete_selected_student,
        )
        self._delete_btn.pack(side="left")

        # Table card
        table_card = tk.Frame(
            self,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=DIMENSIONS["card_pad_x"],
            pady=DIMENSIONS["card_pad_y"],
        )
        table_card.grid(row=1, column=0, sticky="nsew")
        table_card.grid_rowconfigure(1, weight=1)
        table_card.grid_columnconfigure(0, weight=1)

        header_row = tk.Frame(table_card, bg=COLORS["bg_card"])
        header_row.grid(row=0, column=0, sticky="ew", pady=(0, SPACING["sm"]))

        ttk.Label(
            header_row,
            text="Registered Students",
            style="CardHeading.TLabel",
        ).pack(side="left")

        ttk.Label(
            header_row,
            textvariable=self._status_var,
            style="CardMuted.TLabel",
        ).pack(side="right")

        self.table = DataTable(
            table_card,
            columns=(
                TableColumn("id", "ID", width=50, anchor="center", stretch=False),
                TableColumn("roll_number", "Roll No", width=110, anchor="w"),
                TableColumn("full_name", "Full Name", width=170, anchor="w"),
                TableColumn("email", "Email", width=185, anchor="w"),
                TableColumn("phone", "Phone", width=115, anchor="center"),
                TableColumn("department", "Department", width=185, anchor="w"),
                TableColumn("semester", "Sem", width=55, anchor="center", stretch=False),
                TableColumn("gender", "Gender", width=75, anchor="center", stretch=False),
                TableColumn("date_of_birth", "DOB", width=100, anchor="center", stretch=False),
            ),
            height=14,
            empty_message="No students registered yet. Click 'Add Student' to register one.",
            on_select=self._on_row_select,
        )
        self.table.grid(row=1, column=0, sticky="nsew")
        self.table.tree.bind("<Double-1>", lambda _e: self.open_edit_dialog())

    def _on_row_select(self, values: tuple[object, ...]) -> None:
        if not values:
            self._selected_student_id = None
            return
        try:
            self._selected_student_id = int(values[0])
        except (TypeError, ValueError):
            self._selected_student_id = None

    def get_selected_student(self) -> Student | None:
        """Return the currently selected Student from the table, or None."""
        if self._selected_student_id is None:
            return None
        return self._students_by_id.get(self._selected_student_id)

    def _current_filter_params(self) -> tuple[str, str | None, int | None]:
        query = self._search_var.get().strip()
        dept = self._dept_var.get()
        sem = self._sem_var.get()

        department_arg = None if dept == ALL_DEPARTMENTS_OPTION else dept
        semester_arg = None if sem == ALL_SEMESTERS_OPTION else int(sem)
        return query, department_arg, semester_arg

    def apply_filters(self) -> None:
        """Load students matching the current search term and filter dropdowns."""
        try:
            query, department_arg, semester_arg = self._current_filter_params()
            has_filters = bool(query or department_arg is not None or semester_arg is not None)
            students = self._student_service.search_and_filter_students(
                query=query,
                department=department_arg,
                semester=semester_arg,
            )
        except AppError as exc:
            logger.exception("Failed to search/filter students: %s", exc)
            messagebox.showerror("Student Load Error", str(exc))
            return

        if has_filters:
            self.table.set_empty_message("No students match the current search or filters.")
        else:
            self.table.set_empty_message(
                "No students registered yet. Click 'Add Student' to register one."
            )

        self._students_by_id = {s.id: s for s in students if s.id is not None}
        if self._selected_student_id not in self._students_by_id:
            self._selected_student_id = None

        self.table.set_rows(
            [
                {
                    "id": s.id,
                    "roll_number": s.roll_number,
                    "full_name": s.full_name,
                    "email": s.email,
                    "phone": s.phone,
                    "department": s.department,
                    "semester": s.semester,
                    "gender": s.gender,
                    "date_of_birth": s.date_of_birth,
                }
                for s in students
            ]
        )

        count = len(students)
        suffix = "student" if count == 1 else "students"
        self._status_var.set(f"Showing {count} {suffix}")

    def reset_filters(self) -> None:
        """Clear search text and reset department and semester filters."""
        self._search_var.set("")
        self._dept_var.set(ALL_DEPARTMENTS_OPTION)
        self._sem_var.set(ALL_SEMESTERS_OPTION)
        self._selected_student_id = None
        self.apply_filters()

    def refresh(self) -> None:
        """Refresh the student directory table."""
        self.apply_filters()

    def open_add_dialog(self) -> StudentFormDialog:
        """Open the modal dialog to register a new student."""
        return StudentFormDialog(
            self,
            student_service=self._student_service,
            on_success=self.refresh,
            student=None,
        )

    def open_edit_dialog(self) -> StudentFormDialog | None:
        """Open the modal dialog prefilled with the selected student's details."""
        student = self.get_selected_student()
        if student is None:
            messagebox.showinfo(
                "No Student Selected",
                "Please select a student from the table before clicking Edit.",
            )
            return None

        return StudentFormDialog(
            self,
            student_service=self._student_service,
            on_success=self.refresh,
            student=student,
        )

    def delete_selected_student(self, confirm: bool | None = None) -> bool:
        """Delete the selected student after displaying a cascade-warning confirmation."""
        student = self.get_selected_student()
        if student is None or student.id is None:
            messagebox.showinfo(
                "No Student Selected",
                "Please select a student from the table before clicking Delete.",
            )
            return False

        if confirm is None:
            confirmed = messagebox.askyesno(
                "Confirm Student Deletion",
                (
                    f"Are you sure you want to delete {student.full_name} "
                    f"({student.roll_number})?\n\n"
                    "Warning: Deleting this student will permanently remove all "
                    "related attendance and academic marks records."
                ),
                icon="warning",
            )
        else:
            confirmed = confirm

        if not confirmed:
            return False

        try:
            self._student_service.delete_student(student.id)
        except AppError as exc:
            logger.exception("Failed to delete student %s: %s", student.id, exc)
            messagebox.showerror("Delete Error", str(exc))
            return False

        self._selected_student_id = None
        self.refresh()
        return True
