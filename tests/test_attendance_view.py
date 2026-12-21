"""Unit tests for the Phase 6B Attendance Management UI view."""

from datetime import date, timedelta
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from src.database.schema import initialize_database
from src.ui.app_window import AppWindow
from src.ui.views.attendance_view import (
    ALL_STUDENTS_OPTION,
    ALL_SUBJECTS_OPTION,
    AttendanceView,
)


class TestAttendanceView(unittest.TestCase):
    """Covers subject roster loading, bulk marking, duplicates, summaries, and history."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "test_attendance_ui.db"
        initialize_database(self.db_path)

        self.root = tk.Tk()
        self.root.withdraw()
        self.app = AppWindow(self.root, db_path=self.db_path)
        self.app.navigate_to("attendance")
        self.root.update_idletasks()
        self.view: AttendanceView = self.app._views["attendance"]  # type: ignore[assignment]

    def tearDown(self) -> None:
        self.app.shutdown()
        self._tmp_dir.cleanup()

    def _seed_students(self):
        s1 = self.app.student_service.register_student(
            "24AIDS001", "Aarav Sharma", "aarav@college.edu", "9876543210",
            "AI & Data Science", 5, "Male", "2005-03-10",
        )
        s2 = self.app.student_service.register_student(
            "24AIDS002", "Meera Iyer", "meera@college.edu", "9876543211",
            "AI & Data Science", 5, "Female", "2005-06-21",
        )
        # Semester 3 student should NOT appear in Semester 5 subject rosters
        s3 = self.app.student_service.register_student(
            "24AIDS003", "Rohan Das", "rohan@college.edu", "9876543212",
            "AI & Data Science", 3, "Male", "2006-01-15",
        )
        self.view.refresh()
        return s1, s2, s3

    def _select_subject_by_code(self, code: str) -> str:
        for label, subj in self.view._subject_by_label.items():
            if subj.subject_code == code:
                self.view._entry_subject_var.set(label)
                return label
        raise AssertionError(f"Subject {code} not found")

    def test_empty_state_and_invalid_date_error_handling(self) -> None:
        self._select_subject_by_code("AI502")
        self.view.load_students()
        self.assertEqual(len(self.view._loaded_students), 0)
        self.assertIn("No students found in Semester 5", self.view._entry_status_msg.get())

        # Invalid future date rejected cleanly
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        self.view._entry_date_var.set(tomorrow)
        with patch("src.ui.views.attendance_view.messagebox.showerror") as mock_err:
            self.view.load_students()
            mock_err.assert_called_once()

    def test_subject_semester_filtering_status_selection_and_bulk_save(self) -> None:
        s1, s2, s3 = self._seed_students()
        self._select_subject_by_code("AI502")  # Machine Learning (Sem 5)
        self.view._entry_date_var.set("2026-12-10")
        self.view.load_students()

        loaded_ids = {s.id for s in self.view._loaded_students}
        self.assertEqual(loaded_ids, {s1.id, s2.id})
        self.assertNotIn(s3.id, loaded_ids)

        # Toggle statuses and remarks, then verify Select All Present
        self.view._row_status_vars[s1.id].set("Absent")
        self.view._row_status_vars[s2.id].set("Late")
        self.view._row_remark_vars[s2.id].set("Bus delay")
        self.view.select_all_present()
        self.assertEqual(self.view._row_status_vars[s1.id].get(), "Present")
        self.assertEqual(self.view._row_status_vars[s2.id].get(), "Present")

        # Mark s2 Absent and save bulk attendance
        self.view._row_status_vars[s2.id].set("Absent")
        self.assertTrue(self.view.save_attendance())

        # Verify summaries & history updated
        self.assertEqual(self.view.history_table.get_row_count(), 2)
        self.assertEqual(self.view._risk_table.get_row_count(), 1)

    def test_duplicate_date_confirmation_and_intentional_correction(self) -> None:
        s1, s2, _ = self._seed_students()
        self._select_subject_by_code("AI501")  # Sem 5
        self.view._entry_date_var.set("2026-12-09")
        self.view.load_students()
        self.view._row_status_vars[s1.id].set("Present")
        self.view._row_status_vars[s2.id].set("Absent")
        self.assertTrue(self.view.save_attendance())

        # Reload same subject & date -> pre-populates existing statuses and warns
        self.view.load_students()
        self.assertEqual(self.view._row_status_vars[s2.id].get(), "Absent")
        self.assertIn("Existing attendance loaded", self.view._entry_status_msg.get())

        # Modify status and cancel overwrite -> DB should NOT be overwritten
        self.view._row_status_vars[s2.id].set("Present")
        with patch("src.ui.views.attendance_view.messagebox.askyesno", return_value=False) as mock_ask:
            self.assertFalse(self.view.save_attendance())
            mock_ask.assert_called_once()
        summary_before = self.app.attendance_service.get_student_attendance_summary(s2.id)
        self.assertEqual(summary_before["absent_count"], 1)

        # Confirm intentional correction -> DB updates cleanly
        with patch("src.ui.views.attendance_view.messagebox.askyesno", return_value=True):
            self.assertTrue(self.view.save_attendance())
        summary_after = self.app.attendance_service.get_student_attendance_summary(s2.id)
        self.assertEqual(summary_after["present_count"], 1)
        self.assertEqual(summary_after["absent_count"], 0)

    def test_summaries_and_history_date_range_filtering(self) -> None:
        s1, s2, _ = self._seed_students()
        self._select_subject_by_code("AI502")

        for day, s2_status in [("2026-12-01", "Absent"), ("2026-12-05", "Late")]:
            self.view._entry_date_var.set(day)
            self.view.load_students()
            self.view._row_status_vars[s1.id].set("Present")
            self.view._row_status_vars[s2.id].set(s2_status)
            self.assertTrue(self.view.save_attendance())

        # Student summary display for s1 (100%, Good)
        s1_label = next(k for k, v in self.view._student_by_label.items() if v.id == s1.id)
        self.view._summary_student_var.set(s1_label)
        self.view._load_selected_student_summary()
        self.assertIn("100.0%", self.view._student_kpi_var.get())
        self.assertIn("Good", self.view._student_risk_var.get())
        self.assertEqual(self.view._student_summary_table.get_row_count(), 1)

        # Subject summary display
        ml_label = self._select_subject_by_code("AI502")
        self.view._summary_subject_var.set(ml_label)
        self.view._load_selected_subject_summary()
        self.assertIn("Records: 4", self.view._subject_kpi_var.get())

        # History filtering by student & date range
        self.view._hist_student_var.set(s1_label)
        self.view._hist_start_var.set("2026-12-01")
        self.view._hist_end_var.set("2026-12-02")
        self.view.apply_history_filter()
        self.assertEqual(self.view.history_table.get_row_count(), 1)

        # Inverted date range shows error cleanly
        self.view._hist_start_var.set("2026-12-10")
        self.view._hist_end_var.set("2026-12-01")
        with patch("src.ui.views.attendance_view.messagebox.showerror") as mock_err:
            self.view.apply_history_filter()
            mock_err.assert_called_once()

        # Reset restores default 30-day window & all filters
        self.view.reset_history_filter()
        self.assertEqual(self.view._hist_student_var.get(), ALL_STUDENTS_OPTION)
        self.assertEqual(self.view._hist_subject_var.get(), ALL_SUBJECTS_OPTION)
        self.assertEqual(self.view.history_table.get_row_count(), 4)


if __name__ == "__main__":
    unittest.main()
