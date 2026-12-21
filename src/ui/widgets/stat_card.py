"""Reusable KPI summary card widget."""

import tkinter as tk

from src.config import COLORS, FONTS
from src.ui.theme import DIMENSIONS, SPACING


class StatCard(tk.Frame):
    """Card displaying a metric title, prominent KPI value, and caption."""

    def __init__(
        self,
        parent: tk.Misc,
        title: str,
        value: str = "0",
        subtitle: str = "",
        accent_color: str = COLORS["accent"],
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )

        self._accent_bar = tk.Frame(self, bg=accent_color, height=4)
        self._accent_bar.pack(fill="x", side="top")

        body = tk.Frame(self, bg=COLORS["bg_card"])
        body.pack(
            fill="both",
            expand=True,
            padx=DIMENSIONS["card_pad_x"],
            pady=DIMENSIONS["card_pad_y"],
        )

        self._title_var = tk.StringVar(value=title)
        self._value_var = tk.StringVar(value=value)
        self._subtitle_var = tk.StringVar(value=subtitle)

        tk.Label(
            body,
            textvariable=self._title_var,
            bg=COLORS["bg_card"],
            fg=COLORS["text_muted"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x")

        self._value_label = tk.Label(
            body,
            textvariable=self._value_var,
            bg=COLORS["bg_card"],
            fg=COLORS["text_primary"],
            font=FONTS["kpi"],
            anchor="w",
        )
        self._value_label.pack(fill="x", pady=(SPACING["xs"], SPACING["xs"]))

        tk.Label(
            body,
            textvariable=self._subtitle_var,
            bg=COLORS["bg_card"],
            fg=COLORS["text_secondary"],
            font=FONTS["small"],
            anchor="w",
        ).pack(fill="x")

    def set_value(
        self,
        value: str,
        subtitle: str | None = None,
        accent_color: str | None = None,
    ) -> None:
        """Update the displayed metric value, caption, and optional accent color."""
        self._value_var.set(value)
        if subtitle is not None:
            self._subtitle_var.set(subtitle)
        if accent_color is not None:
            self._accent_bar.configure(bg=accent_color)
