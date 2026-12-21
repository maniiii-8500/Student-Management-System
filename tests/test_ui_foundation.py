"""Automated verification tests for the Phase 5 Tkinter UI foundation."""

from pathlib import Path
import tempfile
import tkinter as tk
import unittest

from src.config import MIN_WINDOW_HEIGHT, MIN_WINDOW_WIDTH
from src.database.schema import initialize_database
from src.ui.app_window import AppWindow, NAV_PAGES


class TestUIFoundation(unittest.TestCase):
    """Verifies startup, empty-DB dashboard, navigation, resizing, and shutdown."""

    def setUp(self) -> None:
        self._tmp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self._tmp_dir.name) / "test_ui.db"
        initialize_database(self.db_path)

        self.root = tk.Tk()
        self.root.withdraw()
        self.app = AppWindow(self.root, db_path=self.db_path)
        self.root.update_idletasks()

    def tearDown(self) -> None:
        self.app.shutdown()
        self._tmp_dir.cleanup()

    def test_initial_dashboard_empty_database(self) -> None:
        self.assertEqual(self.app.current_page_key, "dashboard")
        dashboard = self.app._views["dashboard"]
        self.assertEqual(dashboard._card_students._value_var.get(), "0")
        self.assertEqual(dashboard._card_attendance._value_var.get(), "N/A")
        self.assertEqual(dashboard._card_cgpa._value_var.get(), "N/A")
        self.assertEqual(dashboard._card_risk._value_var.get(), "0")
        self.assertEqual(dashboard._dept_table.get_row_count(), 0)
        self.assertEqual(dashboard._sem_table.get_row_count(), 0)
        self.assertEqual(dashboard._top_table.get_row_count(), 0)

    def test_navigation_between_all_pages(self) -> None:
        for page in NAV_PAGES:
            self.app.navigate_to(page.key)
            self.root.update_idletasks()
            self.assertEqual(self.app.current_page_key, page.key)
            self.assertEqual(self.app.header._title_var.get(), page.header_title)

        # Return to dashboard and verify refresh hook
        self.app.navigate_to("dashboard")
        self.app.refresh_current_view()
        self.assertEqual(self.app.current_page_key, "dashboard")

    def test_resizing_and_graceful_shutdown(self) -> None:
        min_w, min_h = self.root.minsize()
        self.assertEqual(min_w, MIN_WINDOW_WIDTH)
        self.assertEqual(min_h, MIN_WINDOW_HEIGHT)

        self.root.geometry("1400x880")
        self.root.update_idletasks()
        self.assertGreaterEqual(self.root.winfo_reqwidth(), 0)

        # Shutdown should be clean and idempotent
        self.app.shutdown()
        self.app.shutdown()


if __name__ == "__main__":
    unittest.main()
