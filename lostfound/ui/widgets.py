"""Reusable interface parts."""

from tkinter import ttk

import customtkinter as ctk

TITLE_COLOR = "#1a3d6d"
MUTED_COLOR = "#5b6b82"


def title(master, text):
    label = ctk.CTkLabel(
        master, text=text, text_color=TITLE_COLOR,
        font=ctk.CTkFont(size=22, weight="bold"),
    )
    label.pack(anchor="w", pady=(0, 12))
    return label


def labelled_entry(master, text, secret=False, width=320, placeholder=""):
    """A caption with a text box below it. Returns the text box."""
    ctk.CTkLabel(master, text=text).pack(anchor="w", pady=(8, 0))
    entry = ctk.CTkEntry(
        master, width=width, show="*" if secret else "",
        placeholder_text=placeholder,
    )
    entry.pack(anchor="w")
    return entry


def style_tables(root):
    style = ttk.Style(root)
    style.theme_use("clam")
    scale = ctk.ScalingTracker.get_widget_scaling(root)
    style.configure("Treeview", rowheight=round(28 * scale), font=("Segoe UI", 10))
    style.configure(
        "Treeview.Heading", font=("Segoe UI", 10, "bold"),
        background="#25558c", foreground="white", padding=6,
    )
    style.map("Treeview.Heading", background=[("active", "#1a3d6d")])


class Table(ctk.CTkFrame):
    """A scrollable table. Double-clicking a row calls on_open(row_id)."""

    def __init__(self, master, columns, on_open=None):
        super().__init__(master, fg_color="white")
        self.on_open = on_open
        names = [name for name, _ in columns]
        self.tree = ttk.Treeview(
            self, columns=names, show="headings", selectmode="browse"
        )
        for name, width in columns:
            self.tree.heading(name, text=name)
            self.tree.column(name, width=width, minwidth=50, anchor="w")
        scrollbar = ctk.CTkScrollbar(self, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side="right", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)
        self.tree.bind("<Double-1>", self._double_click)
        self.tree.bind("<Return>", lambda _event: self._open_selected())

    def set_rows(self, rows):
        """Replace the contents. rows is a list of (row_id, values)."""
        self.tree.delete(*self.tree.get_children())
        for row_id, values in rows:
            self.tree.insert("", "end", iid=str(row_id), values=values)

    def selected_id(self):
        selection = self.tree.selection()
        return selection[0] if selection else None

    def _double_click(self, event):
        if self.tree.identify_row(event.y):
            self._open_selected()

    def _open_selected(self):
        row_id = self.selected_id()
        if row_id is not None and self.on_open:
            self.on_open(row_id)
