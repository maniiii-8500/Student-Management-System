"""Unit tests for the Phase 6C Academic Marks Management UI view."""

from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from src.database.schema import initialize_database
from src.ui.app_window import AppWindow
from src.ui.views.marks_view import MarksView


class TestMarksView(unittest.TestCase):
    """Covers marks entry, validation, duplicates, edit/delete, GPA, and risk UI."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "test_marks_ui.db"
        initialize_database(self.db_path)

        self.root = tk.Tk()
        self.root.withdraw()
        self.app = AppWindow(self.root, db_path=self.db_path)
        self.app.navigate_to("marks")
        self.root.update_idletasks()
        self.view: MarksView = self.app._views["marks"]  # type: ignore[assignment]

    def tearDown(self) -> None:
        self.app.shutdown()
        self._tmp_dir.cleanup()

    def _seed_students(self):
        s_sem3 = self.app.student_service.register_student(
            "24AIDS001", "Aarav Sharma", "aarav@college.edu", "9876543210",
            "AI & Data Science", 3, "Male", "2005-03-10",
        )
        s_sem5 = self.app.student_service.register_student(
            "24AIDS002", "Diya Nair", "diya@college.edu", "9876543211",
            "AI & Data Science", 5, "Female", "2004-11-22",
        )
        self.view.refresh()
        return s_sem3, s_sem5

    def _select_student(self, student_id: int) -> str:
        label = next(k for k, v in self.view._student_by_label.items() if v.id == student_id)
        self.view._student_field.set_value(label)
        self.view._on_entry_student_changed()
        return label

    def _select_subject_code(self, code: str) -> str:
        label = next(k for k, v in self.view._subject_by_label.items() if v.subject_code == code)
        self.view._subject_field.set_value(label)
        return label

    def test_empty_state_and_error_handling(self) -> None:
        self.assertEqual(self.view.marks_table.get_row_count(), 0)
        self.assertEqual(self.view._kpi_overall._value_var.get(), "N/A")
        self.assertEqual(self.view._kpi_sgpa._value_var.get(), "N/A")
        self.assertEqual(self.view._kpi_cgpa._value_var.get(), "N/A")
        self.assertEqual(self.view._kpi_risk._value_var.get(), "No Data")

        # Attempting save with no students registered fails gracefully
        self.assertFalse(self.view.save_marks())
        self.assertNotEqual(self.view._student_field._error_var.get(), "")

    def test_semester_compatibility_validation_and_duplicate_prevention(self) -> None:
        s_sem3, _ = self._seed_students()
        self._select_student(s_sem3.id)

        # Sem 3 student should only see subjects with semester <= 3 (not AI502 or AI601)
        compatible_codes = {sub.subject_code for sub in self.view._subject_by_label.values()}
        self.assertIn("AI301", compatible_codes)
        self.assertNotIn("AI502", compatible_codes)
        self.assertNotIn("AI601", compatible_codes)

        # Even if incompatible subject injected, save_marks blocks it cleanly
        sem6_subj = next(s for s in self.view._all_subjects if s.subject_code == "AI601")
        bad_label = f"{sem6_subj.subject_code} - {sem6_subj.subject_name} (Sem {sem6_subj.semester}, {sem6_subj.credits}cr)"
        self.view._subject_by_label[bad_label] = sem6_subj
        self.view._subject_field.set_value(bad_label)
        self.view._obtained_field.set_value("80")
        self.view._max_field.set_value("100")
        self.assertFalse(self.view.save_marks())
        self.assertIn("not compatible", self.view._entry_banner_var.get().lower())

        # Valid compatible subject + invalid marks (> max) shows inline error
        self._select_subject_code("AI301")
        self.view._exam_field.set_value("Internal 1")
        self.view._obtained_field.set_value("30")
        self.view._max_field.set_value("25")
        self.assertFalse(self.view.save_marks())
        self.assertNotEqual(self.view._obtained_field._error_var.get(), "")

        # Valid save succeeds
        self.view._obtained_field.set_value("22")
        self.assertTrue(self.view.save_marks())
        self.assertEqual(self.view.marks_table.get_row_count(), 1)

        # Duplicate (student, subject, exam_type) is prevented with helpful error
        self._select_subject_code("AI301")
        self.view._exam_field.set_value("Internal 1")
        self.view._obtained_field.set_value("24")
        self.view._max_field.set_value("25")
        self.assertFalse(self.view.save_marks())
        self.assertIn("already exist", self.view._entry_banner_var.get().lower())

    def test_edit_delete_gpa_and_academic_risk_display(self) -> None:
        _, s_sem5 = self._seed_students()
        self._select_student(s_sem5.id)

        # Record AI501 (3 cr): 90/100 -> O (10.0 GP)
        self._select_subject_code("AI501")
        self.view._exam_field.set_value("End Semester")
        self.view._obtained_field.set_value("90")
        self.view._max_field.set_value("100")
        self.assertTrue(self.view.save_marks())

        # Record AI502 (4 cr): 30/100 -> F (0.0 GP) -> Failed subject
        self._select_subject_code("AI502")
        self.view._exam_field.set_value("End Semester")
        self.view._obtained_field.set_value("30")
        self.view._max_field.set_value("100")
        self.assertTrue(self.view.save_marks())

        # Overall = 120/200 = 60.0% (B+), SGPA(Sem 5) = CGPA = (10*3 + 0*4)/7 = 4.29
        self.assertEqual(self.view._kpi_overall._value_var.get(), "60.0%")
        self.assertEqual(self.view._kpi_sgpa._value_var.get(), "4.29")
        self.assertEqual(self.view._kpi_cgpa._value_var.get(), "4.29")
        self.assertEqual(self.view._kpi_risk._value_var.get(), "Good")
        self.assertEqual(self.view.subject_perf_table.get_row_count(), 2)
        self.assertEqual(self.view.failed_table.get_row_count(), 1)

        # Edit AI502 mark from 30 -> 70 (Pass, Grade A / 8.0 GP)
        ai502_item = next(
            iid
            for iid in self.view.marks_table.tree.get_children()
            if self.view.marks_table.tree.set(iid, "subject_code") == "AI502"
        )
        self.view.marks_table.tree.selection_set(ai502_item)
        self.view._on_mark_row_select(self.view.marks_table.tree.item(ai502_item, "values"))
        self.assertTrue(self.view.start_edit_selected())
        self.assertEqual(self.view._obtained_field.get_value(), "30")

        self.view._obtained_field.set_value("70")
        self.assertTrue(self.view.save_marks())
        self.assertEqual(self.view.failed_table.get_row_count(), 0)
        self.assertEqual(self.view._kpi_cgpa._value_var.get(), "8.86")

        # Edit AI501 down to 20 and delete AI502 to test academic risk alert (< 40% -> Critical)
        first_item = self.view.marks_table.tree.get_children()[0]
        self.view.marks_table.tree.selection_set(first_item)
        self.view._on_mark_row_select(self.view.marks_table.tree.item(first_item, "values"))
        self.view.start_edit_selected()
        self.view._obtained_field.set_value("20")
        self.view.save_marks()

        second_item = self.view.marks_table.tree.get_children()[1]
        self.view.marks_table.tree.selection_set(second_item)
        self.view._on_mark_row_select(self.view.marks_table.tree.item(second_item, "values"))
        with patch("src.ui.views.marks_view.messagebox.askyesno", return_value=False):
            self.assertFalse(self.view.delete_selected_mark())
        self.assertEqual(self.view.marks_table.get_row_count(), 2)

        with patch("src.ui.views.marks_view.messagebox.askyesno", return_value=True):
            self.assertTrue(self.view.delete_selected_mark())
        self.assertEqual(self.view.marks_table.get_row_count(), 1)
        self.assertEqual(self.view._kpi_risk._value_var.get(), "Critical")
        self.assertEqual(self.view.academic_risk_table.get_row_count(), 1)


if __name__ == "__main__":
    unittest.main()
