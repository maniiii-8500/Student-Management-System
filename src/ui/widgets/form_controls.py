"""Reusable styled buttons and labeled form input controls."""

from collections.abc import Callable, Sequence
import tkinter as tk
from tkinter import ttk

from src.config import COLORS
from src.ui.theme import SPACING


class StyledButton(ttk.Button):
    """Consistent styled button supporting 'primary', 'secondary', and 'danger' variants."""

    _VARIANT_STYLES = {
        "primary": "Primary.TButton",
        "secondary": "Secondary.TButton",
        "danger": "Danger.TButton",
    }

    def __init__(
        self,
        parent: tk.Misc,
        text: str,
        command: Callable[[], None] | None = None,
        variant: str = "primary",
    ) -> None:
        style_name = self._VARIANT_STYLES.get(variant, "Primary.TButton")
        super().__init__(
            parent,
            text=text,
            style=style_name,
            cursor="hand2",
            command=command,
        )


class FormField(tk.Frame):
    """Reusable labeled Entry or Combobox field with inline validation message support."""

    def __init__(
        self,
        parent: tk.Misc,
        label: str,
        values: Sequence[str] | None = None,
        readonly: bool = False,
    ) -> None:
        super().__init__(parent, bg=COLORS["bg_card"])

        self.variable = tk.StringVar()
        self._error_var = tk.StringVar(value="")

        ttk.Label(self, text=label, style="FieldLabel.TLabel").pack(anchor="w")

        if values is not None:
            state = "readonly" if readonly else "normal"
            self.input_widget: ttk.Entry | ttk.Combobox = ttk.Combobox(
                self,
                textvariable=self.variable,
                values=list(values),
                state=state,
                style="App.TCombobox",
            )
        else:
            self.input_widget = ttk.Entry(
                self,
                textvariable=self.variable,
                style="App.TEntry",
            )

        self.input_widget.pack(fill="x", pady=(SPACING["xs"], 0))

        self._error_label = ttk.Label(
            self,
            textvariable=self._error_var,
            style="FieldError.TLabel",
        )
        self._error_label.pack(anchor="w", pady=(2, 0))

    def get_value(self) -> str:
        """Return trimmed string value from the input field."""
        return self.variable.get().strip()

    def set_value(self, value: object) -> None:
        """Set the input field's displayed value."""
        self.variable.set("" if value is None else str(value))

    def set_error(self, message: str = "") -> None:
        """Display or clear an inline validation error message."""
        self._error_var.set(message)
