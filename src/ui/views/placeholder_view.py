"""Clean placeholder screen for upcoming feature modules."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from src.config import COLORS
from src.ui.theme import DIMENSIONS, SPACING
from src.ui.widgets.form_controls import StyledButton


class PlaceholderView(tk.Frame):
    """Displays module scope for pages scheduled in Phase 6."""

    def __init__(
        self,
        parent: tk.Misc,
        module_title: str,
        description: str,
        on_return_dashboard: Callable[[], None],
    ) -> None:
        super().__init__(parent, bg=COLORS["bg_main"])

        card = tk.Frame(
            self,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
            padx=DIMENSIONS["card_pad_x"] * 2,
            pady=DIMENSIONS["card_pad_y"] * 2,
        )
        card.place(relx=0.5, rely=0.45, anchor="center")

        ttk.Label(
            card,
            text=module_title,
            style="CardHeading.TLabel",
        ).pack(anchor="w")

        ttk.Label(
            card,
            text=description,
            style="CardBody.TLabel",
            wraplength=460,
            justify="left",
        ).pack(anchor="w", pady=(SPACING["sm"], SPACING["lg"]))

        StyledButton(
            card,
            text="Back to Dashboard",
            variant="primary",
            command=on_return_dashboard,
        ).pack(anchor="w")

    def refresh(self) -> None:
        """No-op refresh hook matching full feature views."""
