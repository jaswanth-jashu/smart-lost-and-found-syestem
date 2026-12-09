"""The pages that can be opened from the side menu."""

from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk

from .. import config, items, matching
from ..errors import AppError
from .detail import DetailWindow
from .widgets import MUTED_COLOR, Table, labelled_entry, title

ALL = "All"
SELECT = "Select category"

ITEM_COLUMNS = [
    ("Type", 60), ("Item", 160), ("Category", 100), ("Location", 150),
    ("Date", 90), ("Status", 80),
]


def item_row(row):
    status = f"{row['status']} (hidden)" if row["is_hidden"] else row["status"]
    return row["id"], (
        row["kind"], row["name"], row["category"], row["location"],
        row["event_date"], status,
    )


class Page(ctk.CTkFrame):
    def __init__(self, master, main):
        super().__init__(master, fg_color="transparent")
        self.main = main
        self.app = main.app
        self.build()
        self.refresh()

    def build(self):
        raise NotImplementedError

    def refresh(self):
        """Reload the data shown on the page."""

    def hint(self, text):
        ctk.CTkLabel(self, text=text, text_color=MUTED_COLOR).pack(anchor="w")

    def open_item(self, item_id):
        DetailWindow(self.app, int(item_id), on_change=self.main.refresh)


class DashboardPage(Page):
    def build(self):
        title(self, f"Welcome, {self.app.user.name}")
        self.cards = ctk.CTkFrame(self, fg_color="transparent")
        self.cards.pack(fill="x")

        actions = ctk.CTkFrame(self, fg_color="transparent")
        actions.pack(anchor="w", pady=18)
        for text, page_class in (
            ("Report Lost Item", LostFormPage),
            ("Report Found Item", FoundFormPage),
            ("Search Reports", SearchPage),
        ):
            ctk.CTkButton(
                actions, text=text,
                command=lambda target=page_class: self.main.show_page(target),
            ).pack(side="left", padx=(0, 10))

        self.hint("Recent open reports (double-click a row to view it)")
        self.table = Table(self, ITEM_COLUMNS, on_open=self.open_item)
        self.table.pack(fill="both", expand=True)

    def refresh(self):
        for widget in self.cards.winfo_children():
            widget.destroy()
        numbers = items.statistics(self.app.db, self.app.user)
        for column, (label, number) in enumerate(numbers.items()):
            card = ctk.CTkFrame(self.cards, fg_color="white")
            card.grid(row=0, column=column, padx=(0, 10), sticky="ew")
            self.cards.grid_columnconfigure(column, weight=1, uniform="card")
            ctk.CTkLabel(
                card, text=str(number), font=ctk.CTkFont(size=28, weight="bold"),
                text_color="#25558c",
            ).pack(pady=(12, 0))
            ctk.CTkLabel(card, text=label, text_color=MUTED_COLOR).pack(pady=(0, 12))
        recent = items.search(self.app.db, self.app.user, status="Open")
        recent = sorted(recent, key=lambda row: row["id"], reverse=True)[:20]
        self.table.set_rows([item_row(row) for row in recent])


class ReportFormPage(Page):
    kind = ""

    def build(self):
        self.photo_path = None
        title(self, f"Report {self.kind} Item")
        form = ctk.CTkScrollableFrame(self, fg_color="white")
        form.pack(fill="both", expand=True)
        body = ctk.CTkFrame(form, fg_color="transparent")
        body.pack(anchor="w", padx=20, pady=10)

        self.name = labelled_entry(body, "Item name *", width=460)
        ctk.CTkLabel(body, text="Category *").pack(anchor="w", pady=(8, 0))
        self.category = ctk.CTkOptionMenu(
            body, width=460, values=config.CATEGORIES
        )
        self.category.set(SELECT)
        self.category.pack(anchor="w")

        ctk.CTkLabel(
            body, text="Description * (colour, brand, marks)"
        ).pack(anchor="w", pady=(8, 0))
        self.description = ctk.CTkTextbox(
            body, width=460, height=90, border_width=2
        )
        self.description.pack(anchor="w")

        place = "Last-seen location *" if self.kind == "Lost" else "Found location *"
        self.location = labelled_entry(body, place, width=460)
        self.event_date = labelled_entry(
            body, f"Date {self.kind.lower()} * (YYYY-MM-DD)", width=460
        )
        self.event_date.insert(0, date.today().isoformat())

        photo_row = ctk.CTkFrame(body, fg_color="transparent")
        photo_row.pack(anchor="w", pady=(14, 0))
        ctk.CTkButton(
            photo_row, text="Choose photo (optional)", command=self.choose_photo
        ).pack(side="left")
        self.photo_label = ctk.CTkLabel(
            photo_row, text="No photo selected", text_color=MUTED_COLOR
        )
        self.photo_label.pack(side="left", padx=10)

        ctk.CTkButton(
            body, text="Submit report", width=460, command=self.submit
        ).pack(anchor="w", pady=18)

    def choose_photo(self):
        path = filedialog.askopenfilename(
            parent=self.app, title="Choose a photo",
            filetypes=[("Images", "*.jpg *.jpeg *.png *.gif *.bmp *.webp")],
        )
        if path:
            self.photo_path = path
            self.photo_label.configure(text=Path(path).name)

    def submit(self):
        _, count = items.add_report(
            self.app.db, self.app.user, self.kind,
            name=self.name.get(),
            category=self.category.get(),
            description=self.description.get("1.0", "end"),
            location=self.location.get(),
            event_date=self.event_date.get(),
            photo_source=self.photo_path,
            photo_dir=self.app.photo_dir,
        )
        message = "Your report has been saved."
        if count:
            message += f"\n\nPossible matches found: {count}"
        messagebox.showinfo(config.APP_TITLE, message, parent=self.app)
        self.main.show_page(MatchesPage if count else MyReportsPage)


class LostFormPage(ReportFormPage):
    kind = "Lost"


class FoundFormPage(ReportFormPage):
    kind = "Found"


class SearchPage(Page):
    def build(self):
        title(self, "Search Reports")
        filters = ctk.CTkFrame(self, fg_color="white")
        filters.pack(fill="x", pady=(0, 10))
        for column in range(4):
            filters.grid_columnconfigure(column, weight=1, uniform="filter")

        def cell(row, column):
            frame = ctk.CTkFrame(filters, fg_color="transparent")
            frame.grid(row=row, column=column, padx=8, pady=4, sticky="ew")
            return frame

        def entry(row, column, text, placeholder=""):
            box = labelled_entry(cell(row, column), text, placeholder=placeholder)
            box.pack_configure(fill="x")
            box.bind("<Return>", lambda _event: self.refresh())
            return box

        def menu(row, column, text, values, selected):
            frame = cell(row, column)
            ctk.CTkLabel(frame, text=text).pack(anchor="w", pady=(8, 0))
            option = ctk.CTkOptionMenu(frame, values=values)
            option.set(selected)
            option.pack(fill="x")
            return option

        self.keyword = entry(0, 0, "Keyword")
        self.kind = menu(0, 1, "Type", [ALL] + config.KINDS, ALL)
        self.category = menu(0, 2, "Category", [ALL] + config.CATEGORIES, ALL)
        self.status = menu(0, 3, "Status", [ALL] + config.STATUSES, "Open")
        self.location = entry(1, 0, "Location")
        self.date_from = entry(1, 1, "From date", "YYYY-MM-DD")
        self.date_to = entry(1, 2, "To date", "YYYY-MM-DD")
        buttons = cell(1, 3)
        ctk.CTkButton(buttons, text="Search", command=self.refresh).pack(
            fill="x", pady=(36, 0)
        )

        self.count = ctk.CTkLabel(self, text="", text_color=MUTED_COLOR)
        self.count.pack(anchor="w")
        self.table = Table(self, ITEM_COLUMNS, on_open=self.open_item)
        self.table.pack(fill="both", expand=True)

    def refresh(self):
        def chosen(menu):
            return None if menu.get() == ALL else menu.get()

        rows = items.search(
            self.app.db, self.app.user,
            keyword=self.keyword.get(),
            kind=chosen(self.kind),
            category=chosen(self.category),
            status=chosen(self.status),
            location=self.location.get(),
            date_from=self.date_from.get(),
            date_to=self.date_to.get(),
        )
        self.table.set_rows([item_row(row) for row in rows])
        self.count.configure(
            text=f"{len(rows)} report(s) found. Double-click a row to view it."
        )


class MyReportsPage(Page):
    def build(self):
        title(self, "My Reports")
        self.hint("Double-click a report to update its status or see contact requests.")
        self.table = Table(self, ITEM_COLUMNS, on_open=self.open_item)
        self.table.pack(fill="both", expand=True)

    def refresh(self):
        rows = items.my_reports(self.app.db, self.app.user)
        self.table.set_rows([item_row(row) for row in rows])


class MatchesPage(Page):
    def build(self):
        title(self, "Possible Matches")
        self.hint(
            "A match is only a suggestion, not proof of ownership. "
            "Verify the owner before returning an item."
        )
        self.table = Table(
            self,
            [("Score", 60), ("Lost item", 140), ("Lost at", 140),
             ("Found item", 140), ("Found at", 140)],
            on_open=self.open_pair,
        )
        self.table.pack(fill="both", expand=True, pady=(0, 10))
        buttons = ctk.CTkFrame(self, fg_color="transparent")
        buttons.pack(anchor="w")
        ctk.CTkButton(
            buttons, text="View lost report", command=lambda: self.view(0)
        ).pack(side="left", padx=(0, 10))
        ctk.CTkButton(
            buttons, text="View found report", command=lambda: self.view(1)
        ).pack(side="left")

    def refresh(self):
        rows = matching.list_matches(self.app.db, self.app.user)
        self.table.set_rows([
            (
                f"{row['lost_id']}-{row['found_id']}",
                (f"{row['score']}%", row["lost_name"], row["lost_location"],
                 row["found_name"], row["found_location"]),
            )
            for row in rows
        ])

    def view(self, position):
        pair = self.table.selected_id()
        if pair is None:
            raise AppError("Select a match first.")
        self.open_item(pair.split("-")[position])

    def open_pair(self, pair):
        """Open the other person's report, which is the useful one to read."""
        lost_id, found_id = pair.split("-")
        lost = items.get_item(self.app.db, self.app.user, int(lost_id))
        self.open_item(found_id if lost["user_id"] == self.app.user.id else lost_id)


class AdminPage(Page):
    def build(self):
        title(self, "Admin Dashboard")
        row = ctk.CTkFrame(self, fg_color="transparent")
        row.pack(fill="x", pady=(0, 8))
        self.summary = ctk.CTkLabel(row, text="", text_color=MUTED_COLOR)
        self.summary.pack(side="left")
        self.hint(
            "All reports, including hidden ones. Double-click a report to review it, "
            "change its status or hide it."
        )
        self.table = Table(
            self, [("Reporter", 110)] + ITEM_COLUMNS, on_open=self.open_item
        )
        self.table.pack(fill="both", expand=True)

    def refresh(self):
        rows = items.search(self.app.db, self.app.user)
        self.table.set_rows([
            (item_id, (row["reporter"],) + values)
            for row in rows
            for item_id, values in [item_row(row)]
        ])
        users = self.app.db.query_one("SELECT COUNT(*) AS total FROM users")["total"]
        hidden = sum(row["is_hidden"] for row in rows)
        self.summary.configure(
            text=f"Users: {users}    Reports: {len(rows)}    Hidden: {hidden}"
        )
