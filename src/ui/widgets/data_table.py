"""Reusable sortable and scrollable ttk.Treeview table widget."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
import tkinter as tk
from tkinter import ttk

from src.config import COLORS
from src.ui.theme import SPACING


@dataclass(frozen=True)
class TableColumn:
    """Column specification for DataTable."""

    key: str
    heading: str
    width: int = 120
    anchor: str = "w"
    stretch: bool = True


class DataTable(tk.Frame):
    """Bordered ttk.Treeview wrapper with zebra rows, scrollbars, and empty state."""

    def __init__(
        self,
        parent: tk.Misc,
        columns: Sequence[TableColumn],
        height: int = 8,
        empty_message: str = "No records available.",
        on_select: Callable[[tuple[object, ...]], None] | None = None,
    ) -> None:
        super().__init__(
            parent,
            bg=COLORS["bg_card"],
            highlightbackground=COLORS["border"],
            highlightthickness=1,
        )

        self._columns = list(columns)
        self._on_select = on_select
        self._sort_reverse: dict[str, bool] = {}

        col_keys = [col.key for col in self._columns]
        self.tree = ttk.Treeview(
            self,
            columns=col_keys,
            show="headings",
            height=height,
            style="App.Treeview",
            selectmode="browse",
        )

        self.tree.tag_configure("even", background=COLORS["row_even"])
        self.tree.tag_configure("odd", background=COLORS["row_odd"])

        for col in self._columns:
            self.tree.heading(
                col.key,
                text=col.heading,
                anchor=col.anchor,
                command=lambda k=col.key: self._sort_by_column(k),
            )
            self.tree.column(
                col.key,
                width=col.width,
                minwidth=min(col.width, 60),
                anchor=col.anchor,
                stretch=col.stretch,
            )

        y_scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        x_scroll = ttk.Scrollbar(self, orient="horizontal", command=self.tree.xview)
        self.tree.configure(yscrollcommand=y_scroll.set, xscrollcommand=x_scroll.set)

        self.grid_rowconfigure(0, weight=1)
        self.grid_columnconfigure(0, weight=1)

        self.tree.grid(row=0, column=0, sticky="nsew")
        y_scroll.grid(row=0, column=1, sticky="ns")
        x_scroll.grid(row=1, column=0, sticky="ew")

        self._empty_label = ttk.Label(
            self,
            text=empty_message,
            style="CardMuted.TLabel",
            anchor="center",
        )

        if self._on_select is not None:
            self.tree.bind("<<TreeviewSelect>>", self._handle_select)

    def _handle_select(self, _event: tk.Event) -> None:
        if self._on_select is None:
            return
        selected = self.tree.selection()
        if not selected:
            return
        values = self.tree.item(selected[0], "values")
        self._on_select(values)

    def set_rows(self, rows: Sequence[Sequence[object] | dict[str, object]]) -> None:
        """Replace table rows with new tuples or dictionaries matching column keys."""
        self.clear()
        if not rows:
            self._empty_label.place(relx=0.5, rely=0.55, anchor="center")
            return

        self._empty_label.place_forget()
        for index, row in enumerate(rows):
            if isinstance(row, dict):
                values = [row.get(col.key, "") for col in self._columns]
            else:
                values = list(row)
            tag = "even" if index % 2 == 0 else "odd"
            self.tree.insert("", "end", values=values, tags=(tag,))

    def clear(self) -> None:
        """Remove all rows from the table."""
        for item_id in self.tree.get_children():
            self.tree.delete(item_id)

    def set_empty_message(self, message: str) -> None:
        """Update the empty-state message shown when no rows are loaded."""
        self._empty_label.configure(text=message)

    def _sort_by_column(self, col_key: str) -> None:
        """Sort current rows alphabetically or numerically by clicked column."""
        items = list(self.tree.get_children(""))
        if not items:
            return

        reverse = self._sort_reverse.get(col_key, False)

        def sort_key(item_id: str):
            raw = str(self.tree.set(item_id, col_key)).strip()
            cleaned = raw.rstrip("%")
            try:
                return (0, float(cleaned))
            except ValueError:
                return (1, raw.lower())

        items.sort(key=sort_key, reverse=reverse)
        for idx, item_id in enumerate(items):
            self.tree.move(item_id, "", idx)
            self.tree.item(item_id, tags=("even" if idx % 2 == 0 else "odd",))

        self._sort_reverse[col_key] = not reverse
        self.update_idletasks()

    def get_row_count(self) -> int:
        """Return number of rows currently displayed."""
        return len(self.tree.get_children(""))
