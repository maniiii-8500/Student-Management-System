"""Reusable dark navy sidebar navigation widget."""

from collections.abc import Callable
import tkinter as tk
from tkinter import ttk

from src.config import APP_VERSION, COLORS
from src.ui.theme import DIMENSIONS, SPACING


class Sidebar(tk.Frame):
    """Left navigation rail with brand title, navigation items, and version footer."""

    def __init__(
        self,
        parent: tk.Misc,
        items: list[tuple[str, str]],
        on_select: Callable[[str], None],
        brand_title: str = "SMS Portal",
        brand_subtitle: str = "B.Tech AI & Data Science",
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_sidebar"],
            width=DIMENSIONS["sidebar_width"],
        )
        self.pack_propagate(False)

        self._on_select = on_select
        self._buttons: dict[str, ttk.Button] = {}
        self._active_key: str | None = None

        self._build_brand(brand_title, brand_subtitle)
        self._build_navigation(items)
        self._build_footer()

    def _build_brand(self, brand_title: str, brand_subtitle: str) -> None:
        brand_frame = tk.Frame(self, bg=COLORS["bg_sidebar"])
        brand_frame.pack(fill="x", padx=SPACING["lg"], pady=(SPACING["lg"], SPACING["md"]))

        ttk.Label(
            brand_frame,
            text=brand_title,
            style="SidebarBrand.TLabel",
        ).pack(anchor="w")

        ttk.Label(
            brand_frame,
            text=brand_subtitle,
            style="SidebarSub.TLabel",
        ).pack(anchor="w", pady=(2, 0))

        tk.Frame(self, bg="#1E293B", height=1).pack(fill="x", padx=SPACING["md"], pady=(0, SPACING["md"]))

    def _build_navigation(self, items: list[tuple[str, str]]) -> None:
        nav_container = tk.Frame(self, bg=COLORS["bg_sidebar"])
        nav_container.pack(fill="both", expand=True, padx=SPACING["sm"])

        for key, label in items:
            btn = ttk.Button(
                nav_container,
                text=label,
                style="Nav.TButton",
                cursor="hand2",
                command=lambda target=key: self._on_select(target),
            )
            btn.pack(fill="x", pady=3)
            self._buttons[key] = btn

    def _build_footer(self) -> None:
        tk.Frame(self, bg="#1E293B", height=1).pack(fill="x", padx=SPACING["md"])
        footer = tk.Frame(self, bg=COLORS["bg_sidebar"])
        footer.pack(fill="x", padx=SPACING["lg"], pady=SPACING["md"])

        ttk.Label(
            footer,
            text=f"Version {APP_VERSION} | SQLite",
            style="SidebarSub.TLabel",
        ).pack(anchor="w")

    def set_active(self, key: str) -> None:
        """Highlight the active navigation button."""
        if self._active_key and self._active_key in self._buttons:
            self._buttons[self._active_key].configure(style="Nav.TButton")

        if key in self._buttons:
            self._buttons[key].configure(style="NavActive.TButton")
            self._active_key = key
