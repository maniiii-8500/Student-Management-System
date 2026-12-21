"""Reusable top header bar widget for page titles and global actions."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from src.config import COLORS
from src.ui.theme import DIMENSIONS, SPACING


class HeaderBar(tk.Frame):
    """Displays the current page title, subtitle, and an optional refresh action."""

    def __init__(
        self,
        parent: tk.Misc,
        on_refresh: Callable[[], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_card"],
            height=DIMENSIONS["header_height"],
        )
        self.pack_propagate(False)

        inner = tk.Frame(self, bg=COLORS["bg_card"])
        inner.pack(fill="both", expand=True, padx=SPACING["lg"], pady=SPACING["sm"])

        title_col = tk.Frame(inner, bg=COLORS["bg_card"])
        title_col.pack(side="left", fill="y")

        self._title_var = tk.StringVar(value="")
        self._subtitle_var = tk.StringVar(value="")

        ttk.Label(
            title_col,
            textvariable=self._title_var,
            style="Title.TLabel",
        ).pack(anchor="w")

        ttk.Label(
            title_col,
            textvariable=self._subtitle_var,
            style="Subtitle.TLabel",
        ).pack(anchor="w")

        if on_refresh is not None:
            ttk.Button(
                inner,
                text="Refresh",
                style="Secondary.TButton",
                cursor="hand2",
                command=on_refresh,
            ).pack(side="right", pady=SPACING["xs"])

        tk.Frame(self, bg=COLORS["border"], height=1).pack(side="bottom", fill="x")

    def set_header(self, title: str, subtitle: str) -> None:
        """Update the displayed page title and subtitle."""
        self._title_var.set(title)
        self._subtitle_var.set(subtitle)
