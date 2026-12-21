"""Custom domain exceptions for the Student Management System.

Separating application-specific exceptions lets the service and repository
layers report clear, structured errors that the Tkinter UI can display as
clean dialogs without exposing raw SQLite or Python stack traces.
"""


class AppError(Exception):
    """Base exception for all expected application errors."""


class ValidationError(AppError):
    """Raised when user input fails format, range, or required-field checks."""

    def __init__(self, message: str, field: str | None = None) -> None:
        super().__init__(message)
        self.field = field


class DuplicateRecordError(AppError):
    """Raised when inserting or updating violates a uniqueness constraint."""


class RecordNotFoundError(AppError):
    """Raised when a requested student, subject, or academic record does not exist."""


class DatabaseError(AppError):
    """Raised when an unexpected SQLite failure occurs."""


class ExportError(AppError):
    """Raised when exporting a report (e.g., CSV) fails."""
