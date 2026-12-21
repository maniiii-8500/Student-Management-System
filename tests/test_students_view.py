"""Unit tests for the Phase 6A Student Management UI view."""

from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from src.database.schema import initialize_database
from src.ui.app_window import AppWindow
from src.ui.views.students_view import (
    ALL_DEPARTMENTS_OPTION,
    ALL_SEMESTERS_OPTION,
    StudentsView,
)


class TestStudentsView(unittest.TestCase):
    """Covers CRUD dialogs, search/filters, empty state, and error handling."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "test_students_ui.db"
        initialize_database(self.db_path)

        self.root = tk.Tk()
        self.root.withdraw()
        self.app = AppWindow(self.root, db_path=self.db_path)
        self.app.navigate_to("students")
        self.root.update_idletasks()
        self.view: StudentsView = self.app._views["students"]  # type: ignore[assignment]

    def tearDown(self) -> None:
        self.app.shutdown()
        self._tmp_dir.cleanup()

    def _fill_and_submit_dialog(
        self,
        dialog,
        roll: str,
        name: str,
        email: str,
        phone: str = "9876543210",
        dept: str = "AI & Data Science",
        sem: str = "5",
        gender: str = "Male",
        dob: str = "2005-04-12",
    ) -> None:
        dialog._fields["roll_number"].set_value(roll)
        dialog._fields["full_name"].set_value(name)
        dialog._fields["email"].set_value(email)
        dialog._fields["phone"].set_value(phone)
        dialog._fields["department"].set_value(dept)
        dialog._fields["semester"].set_value(sem)
        dialog._fields["gender"].set_value(gender)
        dialog._fields["date_of_birth"].set_value(dob)
        dialog.submit()

    def test_empty_state_rendering(self) -> None:
        self.assertEqual(self.view.table.get_row_count(), 0)
        self.assertEqual(self.view._status_var.get(), "Showing 0 students")
        self.assertIn("No students registered yet", self.view.table._empty_label.cget("text"))

    def test_register_validation_and_duplicate_handling(self) -> None:
        dialog = self.view.open_add_dialog()
        # Invalid email should stay open and display inline error
        self._fill_and_submit_dialog(
            dialog,
            roll="24AIDS001",
            name="Aarav Sharma",
            email="not-an-email",
        )
        self.assertTrue(dialog.winfo_exists())
        self.assertNotEqual(dialog._fields["email"]._error_var.get(), "")
        self.assertEqual(self.view.table.get_row_count(), 0)

        # Valid submission closes dialog and refreshes table
        self._fill_and_submit_dialog(
            dialog,
            roll="24AIDS001",
            name="Aarav Sharma",
            email="aarav@college.edu",
        )
        self.assertFalse(dialog.winfo_exists())
        self.assertEqual(self.view.table.get_row_count(), 1)
        self.assertEqual(self.view._status_var.get(), "Showing 1 student")

        # Duplicate roll number keeps dialog open and reports error
        dup_dialog = self.view.open_add_dialog()
        self._fill_and_submit_dialog(
            dup_dialog,
            roll="24AIDS001",
            name="Someone Else",
            email="other@college.edu",
        )
        self.assertTrue(dup_dialog.winfo_exists())
        self.assertIn("roll number", dup_dialog._form_error_var.get().lower())
        dup_dialog.destroy()

    def test_edit_search_filter_reset_and_delete(self) -> None:
        d1 = self.view.open_add_dialog()
        self._fill_and_submit_dialog(
            d1, "24AIDS001", "Aarav Sharma", "aarav@college.edu",
            dept="AI & Data Science", sem="5",
        )
        d2 = self.view.open_add_dialog()
        self._fill_and_submit_dialog(
            d2, "24CSE002", "Diya Nair", "diya@college.edu",
            dept="Computer Science & Engineering", sem="3", gender="Female",
        )
        self.assertEqual(self.view.table.get_row_count(), 2)

        # Select first row and verify Edit prefills values
        first_item = self.view.table.tree.get_children()[0]
        self.view.table.tree.selection_set(first_item)
        self.view._on_row_select(self.view.table.tree.item(first_item, "values"))

        edit_dialog = self.view.open_edit_dialog()
        self.assertIsNotNone(edit_dialog)
        self.assertEqual(edit_dialog._fields["roll_number"].get_value(), "24AIDS001")
        self.assertEqual(edit_dialog._fields["full_name"].get_value(), "Aarav Sharma")
        edit_dialog._fields["full_name"].set_value("Aarav V. Sharma")
        edit_dialog._fields["semester"].set_value("6")
        edit_dialog.submit()

        updated = self.app.student_service.search_students("24AIDS001")[0]
        self.assertEqual(updated.full_name, "Aarav V. Sharma")
        self.assertEqual(updated.semester, 6)

        # Search by name / roll / email
        self.view._search_var.set("diya@college")
        self.view.apply_filters()
        self.assertEqual(self.view.table.get_row_count(), 1)

        # Filter by department and semester with no match shows filtered empty message
        self.view._search_var.set("")
        self.view._dept_var.set("Information Technology")
        self.view.apply_filters()
        self.assertEqual(self.view.table.get_row_count(), 0)
        self.assertIn("match the current search", self.view.table._empty_label.cget("text"))

        # Reset restores all rows
        self.view.reset_filters()
        self.assertEqual(self.view._dept_var.get(), ALL_DEPARTMENTS_OPTION)
        self.assertEqual(self.view._sem_var.get(), ALL_SEMESTERS_OPTION)
        self.assertEqual(self.view.table.get_row_count(), 2)

        # Delete confirmation warning and cancel vs confirm
        item_to_delete = self.view.table.tree.get_children()[0]
        self.view.table.tree.selection_set(item_to_delete)
        self.view._on_row_select(self.view.table.tree.item(item_to_delete, "values"))

        with patch("src.ui.views.students_view.messagebox.askyesno", return_value=False) as mock_ask:
            self.assertFalse(self.view.delete_selected_student())
            warning_msg = mock_ask.call_args[0][1].lower()
            self.assertIn("attendance", warning_msg)
            self.assertIn("marks", warning_msg)
        self.assertEqual(self.view.table.get_row_count(), 2)

        with patch("src.ui.views.students_view.messagebox.askyesno", return_value=True):
            self.assertTrue(self.view.delete_selected_student())
        self.assertEqual(self.view.table.get_row_count(), 1)


if __name__ == "__main__":
    unittest.main()
