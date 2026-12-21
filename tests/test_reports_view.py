"""Unit tests for the Phase 6D Reports & Analytics UI view."""

import csv
from pathlib import Path
import tempfile
import tkinter as tk
import unittest
from unittest.mock import patch

from src.database.schema import initialize_database
from src.repositories.subject_repository import SubjectRepository
from src.ui.app_window import AppWindow
from src.ui.views.reports_view import ReportsView


class TestReportsView(unittest.TestCase):
    """Covers overview stats, summaries, rankings, risk tabs, student reports, and CSV exports."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp_dir.name)
        self.db_path = self.tmp_path / "test_reports_ui.db"
        initialize_database(self.db_path)

        self.root = tk.Tk()
        self.root.withdraw()
        self.app = AppWindow(self.root, db_path=self.db_path)
        self.app.navigate_to("reports")
        self.root.update_idletasks()
        self.view: ReportsView = self.app._views["reports"]  # type: ignore[assignment]

    def tearDown(self) -> None:
        self.app.shutdown()
        self._tmp_dir.cleanup()

    def _seed_academic_data(self):
        s1 = self.app.student_service.register_student(
            "24AIDS001", "Aarav Sharma", "aarav@college.edu", "9876543210",
            "AI & Data Science", 5, "Male", "2005-03-10",
        )
        s2 = self.app.student_service.register_student(
            "24CSE002", "Diya Nair", "diya@college.edu", "9876543211",
            "Computer Science & Engineering", 3, "Female", "2005-07-15",
        )
        sub_repo = SubjectRepository(self.db_path)
        sub_ml = next(s for s in sub_repo.get_by_semester(5) if s.subject_code == "AI502")
        sub_dbms = next(s for s in sub_repo.get_by_semester(3) if s.subject_code == "AI301")

        # s1: high performer (92/100, 100% attendance)
        self.app.academic_service.record_marks(s1.id, sub_ml.id, "End Semester", 92, 100)
        self.app.attendance_service.record_attendance(s1.id, sub_ml.id, "2026-12-01", "Present")

        # s2: failed & attendance risk (32/100, 0% attendance)
        self.app.academic_service.record_marks(s2.id, sub_dbms.id, "End Semester", 32, 100)
        self.app.attendance_service.record_attendance(s2.id, sub_dbms.id, "2026-12-01", "Absent")

        self.view.refresh()
        return s1, s2

    def test_empty_state_rendering(self) -> None:
        self.assertEqual(self.view._kpi_total_students._value_var.get(), "0")
        self.assertEqual(self.view._kpi_avg_attendance._value_var.get(), "N/A")
        self.assertEqual(self.view._kpi_avg_academic._value_var.get(), "N/A")
        self.assertEqual(self.view._kpi_risk_counts._value_var.get(), "0")
        self.assertEqual(self.view.dept_table.get_row_count(), 0)
        self.assertEqual(self.view.sem_table.get_row_count(), 0)
        self.assertEqual(self.view.top_performers_table.get_row_count(), 0)
        self.assertEqual(self.view.combined_risk_table.get_row_count(), 0)

        with patch("src.ui.views.reports_view.messagebox.showinfo") as mock_info:
            self.assertIsNone(self.view.export_selected_student_report_csv())
            mock_info.assert_called_once()

    def test_overview_summaries_rankings_risk_and_student_report(self) -> None:
        s1, s2 = self._seed_academic_data()

        # Overview KPIs
        self.assertEqual(self.view._kpi_total_students._value_var.get(), "2")
        self.assertEqual(self.view._kpi_avg_attendance._value_var.get(), "50.0%")
        self.assertEqual(self.view._kpi_avg_academic._value_var.get(), "62.0%")
        self.assertEqual(self.view._kpi_risk_counts._value_var.get(), "1")

        # Department & Semester summaries
        self.assertEqual(self.view.dept_table.get_row_count(), 2)
        self.assertEqual(self.view.sem_table.get_row_count(), 2)

        # Top Performers and adjustable Top-N limit
        self.assertEqual(self.view.top_performers_table.get_row_count(), 2)
        self.view._top_limit_var.set("1")
        self.view.refresh_top_performers()
        self.assertEqual(self.view.top_performers_table.get_row_count(), 1)
        top_item = self.view.top_performers_table.tree.get_children()[0]
        self.assertEqual(self.view.top_performers_table.tree.set(top_item, "roll_number"), "24AIDS001")

        # Risk reports
        self.assertEqual(self.view.attendance_risk_table.get_row_count(), 1)
        self.assertEqual(self.view.academic_risk_table.get_row_count(), 1)
        self.assertEqual(self.view.combined_risk_table.get_row_count(), 1)

        # Individual student report for s2 (Critical risk + 1 failed subject)
        s2_label = next(k for k, v in self.view._student_by_label.items() if v.id == s2.id)
        self.view._selected_student_var.set(s2_label)
        self.view.load_selected_student_report()

        self.assertEqual(self.view._sr_gpa._value_var.get(), "0.00 / 0.00")
        self.assertEqual(self.view._sr_attendance._value_var.get(), "0.0%")
        self.assertEqual(self.view._sr_acad_risk._value_var.get(), "Critical")
        self.assertEqual(self.view._sr_att_risk._value_var.get(), "Critical")
        self.assertEqual(self.view.student_marks_table.get_row_count(), 1)
        self.assertEqual(self.view.student_att_table.get_row_count(), 1)
        self.assertEqual(self.view.student_failed_table.get_row_count(), 1)

        # Switch to s1 (Good standing, 0 failed subjects)
        s1_label = next(k for k, v in self.view._student_by_label.items() if v.id == s1.id)
        self.view._selected_student_var.set(s1_label)
        self.view.load_selected_student_report()
        self.assertEqual(self.view._sr_acad_risk._value_var.get(), "Good")
        self.assertEqual(self.view.student_failed_table.get_row_count(), 0)

    def test_csv_exports_overwrite_protection_and_error_handling(self) -> None:
        self._seed_academic_data()
        out_dir = self.tmp_path / "exports"
        out_dir.mkdir(exist_ok=True)

        export_targets = [
            (self.view.export_students_csv, out_dir / "students.csv"),
            (self.view.export_attendance_csv, out_dir / "attendance.csv"),
            (self.view.export_marks_csv, out_dir / "marks.csv"),
            (self.view.export_selected_student_report_csv, out_dir / "student_report.csv"),
        ]

        for action, target_file in export_targets:
            with (
                patch("src.ui.views.reports_view.filedialog.asksaveasfilename", return_value=str(target_file)),
                patch("src.ui.views.reports_view.messagebox.showinfo") as mock_info,
            ):
                result = action()
                self.assertEqual(result, target_file)
                self.assertTrue(target_file.exists())
                mock_info.assert_called_once()
                with target_file.open("r", encoding="utf-8") as handle:
                    self.assertGreaterEqual(len(list(csv.reader(handle))), 2)

        # Cancel dialog returns None
        with patch("src.ui.views.reports_view.filedialog.asksaveasfilename", return_value=""):
            self.assertIsNone(self.view.export_students_csv())

        # Existing file is NOT overwritten if user declines confirmation
        existing = out_dir / "students.csv"
        existing.write_text("KEEP_ME\n", encoding="utf-8")
        with (
            patch("src.ui.views.reports_view.filedialog.asksaveasfilename", return_value=str(existing)),
            patch("src.ui.views.reports_view.messagebox.askyesno", return_value=False) as mock_ask,
        ):
            self.assertIsNone(self.view.export_students_csv())
            mock_ask.assert_called_once()
            self.assertEqual(existing.read_text(encoding="utf-8"), "KEEP_ME\n")

        # Existing file IS overwritten if user confirms
        with (
            patch("src.ui.views.reports_view.filedialog.asksaveasfilename", return_value=str(existing)),
            patch("src.ui.views.reports_view.messagebox.askyesno", return_value=True),
            patch("src.ui.views.reports_view.messagebox.showinfo"),
        ):
            self.assertEqual(self.view.export_students_csv(), existing)
            self.assertIn("Roll Number", existing.read_text(encoding="utf-8"))

        # Invalid extension triggers error dialog cleanly
        bad_file = out_dir / "invalid.txt"
        with (
            patch("src.ui.views.reports_view.filedialog.asksaveasfilename", return_value=str(bad_file)),
            patch("src.ui.views.reports_view.messagebox.showerror") as mock_err,
        ):
            self.assertIsNone(self.view.export_students_csv())
            mock_err.assert_called_once()


if __name__ == "__main__":
    unittest.main()
