"""Centralized Tkinter/ttk styling, spacing, and dimension tokens."""

import tkinter as tk
from tkinter import ttk

from src.config import COLORS, FONTS

SPACING: dict[str, int] = {
    "xs": 4,
    "sm": 8,
    "md": 14,
    "lg": 20,
    "xl": 28,
}

DIMENSIONS: dict[str, int] = {
    "sidebar_width": 236,
    "header_height": 70,
    "card_pad_x": 18,
    "card_pad_y": 14,
    "button_pad_x": 14,
    "button_pad_y": 7,
    "table_row_height": 32,
}


def configure_theme(root: tk.Misc) -> ttk.Style:
    """Configure consistent ttk styles on the root window using the `clam` theme."""
    style = ttk.Style(root)
    style.theme_use("clam")

    # Frames
    style.configure("Main.TFrame", background=COLORS["bg_main"])
    style.configure("Card.TFrame", background=COLORS["bg_card"])
    style.configure("Header.TFrame", background=COLORS["bg_card"])
    style.configure("Sidebar.TFrame", background=COLORS["bg_sidebar"])

    # Labels (main workspace)
    style.configure(
        "Main.TLabel",
        background=COLORS["bg_main"],
        foreground=COLORS["text_primary"],
        font=FONTS["body"],
    )
    style.configure(
        "Title.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        font=FONTS["title"],
    )
    style.configure(
        "Subtitle.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_muted"],
        font=FONTS["small"],
    )
    style.configure(
        "SectionHeading.TLabel",
        background=COLORS["bg_main"],
        foreground=COLORS["text_primary"],
        font=FONTS["heading"],
    )
    style.configure(
        "CardHeading.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        font=FONTS["subheading"],
    )
    style.configure(
        "CardBody.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_secondary"],
        font=FONTS["body"],
    )
    style.configure(
        "CardMuted.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_muted"],
        font=FONTS["small"],
    )
    style.configure(
        "FieldLabel.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        font=FONTS["body_bold"],
    )
    style.configure(
        "FieldError.TLabel",
        background=COLORS["bg_card"],
        foreground=COLORS["danger"],
        font=FONTS["small"],
    )

    # Labels (sidebar)
    style.configure(
        "SidebarBrand.TLabel",
        background=COLORS["bg_sidebar"],
        foreground=COLORS["text_on_dark"],
        font=("Segoe UI", 14, "bold"),
    )
    style.configure(
        "SidebarSub.TLabel",
        background=COLORS["bg_sidebar"],
        foreground="#94A3B8",
        font=FONTS["small"],
    )

    # Buttons
    btn_pad = (DIMENSIONS["button_pad_x"], DIMENSIONS["button_pad_y"])
    style.configure(
        "Primary.TButton",
        background=COLORS["accent"],
        foreground=COLORS["text_on_dark"],
        font=FONTS["body_bold"],
        borderwidth=0,
        focusthickness=0,
        padding=btn_pad,
    )
    style.map(
        "Primary.TButton",
        background=[("active", COLORS["accent_hover"]), ("disabled", "#94A3B8")],
        foreground=[("disabled", "#E2E8F0")],
    )

    style.configure(
        "Secondary.TButton",
        background=COLORS["bg_main"],
        foreground=COLORS["text_primary"],
        font=FONTS["body_bold"],
        borderwidth=1,
        bordercolor=COLORS["border"],
        focusthickness=0,
        padding=btn_pad,
    )
    style.map(
        "Secondary.TButton",
        background=[("active", COLORS["border"])],
    )

    style.configure(
        "Danger.TButton",
        background=COLORS["danger"],
        foreground=COLORS["text_on_dark"],
        font=FONTS["body_bold"],
        borderwidth=0,
        focusthickness=0,
        padding=btn_pad,
    )
    style.map(
        "Danger.TButton",
        background=[("active", "#B91C1C")],
    )

    # Sidebar Navigation Buttons
    style.configure(
        "Nav.TButton",
        background=COLORS["bg_sidebar"],
        foreground="#CBD5E1",
        font=("Segoe UI", 10, "bold"),
        anchor="w",
        borderwidth=0,
        focusthickness=0,
        padding=(18, 11),
    )
    style.map(
        "Nav.TButton",
        background=[("active", COLORS["bg_sidebar_hover"])],
        foreground=[("active", COLORS["text_on_dark"])],
    )

    style.configure(
        "NavActive.TButton",
        background=COLORS["bg_sidebar_active"],
        foreground=COLORS["text_on_dark"],
        font=("Segoe UI", 10, "bold"),
        anchor="w",
        borderwidth=0,
        focusthickness=0,
        padding=(18, 11),
    )
    style.map(
        "NavActive.TButton",
        background=[("active", COLORS["accent_hover"])],
    )

    # Inputs
    style.configure(
        "App.TEntry",
        fieldbackground=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        lightcolor=COLORS["accent"],
        darkcolor=COLORS["border"],
        padding=(8, 6),
        font=FONTS["body"],
    )
    style.configure(
        "App.TCombobox",
        fieldbackground=COLORS["bg_card"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        padding=(8, 5),
        font=FONTS["body"],
    )

    # Treeview Tables
    style.configure(
        "App.Treeview",
        background=COLORS["row_even"],
        fieldbackground=COLORS["row_even"],
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        rowheight=DIMENSIONS["table_row_height"],
        font=FONTS["body"],
    )
    style.map(
        "App.Treeview",
        background=[("selected", "#DBEAFE")],
        foreground=[("selected", COLORS["text_primary"])],
    )
    style.configure(
        "App.Treeview.Heading",
        background="#F1F5F9",
        foreground=COLORS["text_primary"],
        bordercolor=COLORS["border"],
        relief="flat",
        padding=(10, 8),
        font=FONTS["body_bold"],
    )
    style.map(
        "App.Treeview.Heading",
        background=[("active", "#E2E8F0")],
    )

    return style
