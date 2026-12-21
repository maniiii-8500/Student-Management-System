"""Application entry point for the Student Management System."""

import tkinter as tk
from tkinter import messagebox

from src.config import DB_PATH
from src.database.schema import initialize_database
from src.ui.app_window import AppWindow
from src.utils.logger import setup_logger

logger = setup_logger("sms.main")


def main() -> None:
    """Initialize SQLite schema and launch the Tkinter desktop application."""
    try:
        initialize_database(DB_PATH)
        root = tk.Tk()
        AppWindow(root, db_path=DB_PATH)
        logger.info("Application started successfully.")
        root.mainloop()
    except Exception as exc:
        logger.exception("Fatal error during application startup: %s", exc)
        try:
            messagebox.showerror(
                "Startup Error",
                f"Unable to start Student Management System:\n{exc}",
            )
        except tk.TclError:
            pass
        raise


if __name__ == "__main__":
    main()
