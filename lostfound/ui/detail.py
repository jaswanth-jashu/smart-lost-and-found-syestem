"""The window that shows one report."""

from tkinter import messagebox

import customtkinter as ctk
from PIL import Image

from .. import config, items
from .widgets import MUTED_COLOR, title

PHOTO_SIZE = (360, 260)


class DetailWindow(ctk.CTkToplevel):
    def __init__(self, app, item_id, on_change):
        super().__init__(app)
        self.app = app
        self.item_id = item_id
        self.on_change = on_change
        self.title("Report details")
        self.geometry("520x620")
        self.transient(app)
        self.body = ctk.CTkScrollableFrame(self, fg_color="white")
        self.body.pack(fill="both", expand=True)
        self.draw()
        # CustomTkinter windows need a moment before they can take the focus.
        self.after(200, self._take_focus)

    def _take_focus(self):
        self.lift()
        self.focus_force()
        self.grab_set()

    def draw(self):
        item = items.get_item(self.app.db, self.app.user, self.item_id)
        # Reuse the scrollable frame and replace only what is inside it.
        for widget in self.body.winfo_children():
            widget.destroy()

        title(self.body, f"{item['kind']}: {item['name']}")
        place = "Last seen at" if item["kind"] == "Lost" else "Found at"
        details = [
            ("Category", item["category"]),
            (place, item["location"]),
            ("Date", item["event_date"]),
            ("Reported by", item["reporter"]),
            ("Status", item["status"]),
            ("Description", item["description"]),
        ]
        if item["is_hidden"]:
            details.insert(0, ("Note", "Hidden by an administrator"))
        for label, value in details:
            ctk.CTkLabel(
                self.body, text=label, text_color=MUTED_COLOR
            ).pack(anchor="w", pady=(6, 0))
            ctk.CTkLabel(
                self.body, text=value, wraplength=440, justify="left"
            ).pack(anchor="w")

        self._draw_photo(item["photo"])
        self._draw_actions(item)

    def _draw_photo(self, file_name):
        if not file_name:
            return
        try:
            with Image.open(self.app.photo_dir / file_name) as picture:
                picture.load()
        except OSError:
            ctk.CTkLabel(
                self.body, text="The photo could not be loaded.",
                text_color=MUTED_COLOR,
            ).pack(anchor="w", pady=10)
            return
        scale = min(PHOTO_SIZE[0] / picture.width, PHOTO_SIZE[1] / picture.height, 1)
        size = (round(picture.width * scale), round(picture.height * scale))
        image = ctk.CTkImage(light_image=picture, size=size)
        ctk.CTkLabel(self.body, text="", image=image).pack(anchor="w", pady=12)

    def _draw_actions(self, item):
        user = self.app.user
        owner = item["user_id"] == user.id

        if not owner and item["status"] == "Open" and not item["is_hidden"]:
            ctk.CTkButton(
                self.body, text="Contact reporter", command=self.contact
            ).pack(anchor="w", pady=(16, 0))

        if owner or user.is_admin:
            ctk.CTkLabel(
                self.body, text="Update status", text_color=MUTED_COLOR
            ).pack(anchor="w", pady=(16, 0))
            menu = ctk.CTkOptionMenu(
                self.body, values=config.STATUSES, command=self.change_status
            )
            menu.set(item["status"])
            menu.pack(anchor="w")

            requests = items.contact_requests(self.app.db, user, self.item_id)
            if requests:
                lines = "\n".join(
                    f"{row['name']} ({row['email']}) - {row['created_at']}"
                    for row in requests
                )
                ctk.CTkLabel(
                    self.body, text="Contact requests", text_color=MUTED_COLOR
                ).pack(anchor="w", pady=(16, 0))
                ctk.CTkLabel(
                    self.body, text=lines, wraplength=440, justify="left"
                ).pack(anchor="w")

        if user.is_admin:
            hidden = bool(item["is_hidden"])
            ctk.CTkButton(
                self.body,
                text="Show report again" if hidden else "Hide inappropriate report",
                fg_color="#8b2f3c", hover_color="#6f2530",
                command=lambda: self.change_visibility(not hidden),
            ).pack(anchor="w", pady=16)

    def contact(self):
        agreed = messagebox.askyesno(
            config.APP_TITLE,
            "Your name and email will be shared with the reporter, and you will "
            "see the reporter's email. Continue?",
            parent=self,
        )
        if not agreed:
            return
        name, email = items.request_contact(self.app.db, self.app.user, self.item_id)
        messagebox.showinfo(
            "Contact details",
            f"{name}\n{email}\n\nVerify ownership before arranging a return.",
            parent=self,
        )

    def change_status(self, status):
        items.set_status(self.app.db, self.app.user, self.item_id, status)
        self._reload()

    def change_visibility(self, hidden):
        items.set_hidden(self.app.db, self.app.user, self.item_id, hidden)
        self._reload()

    def _reload(self):
        self.on_change()
        # Redraw after the current click has finished, because the clicked
        # widget is replaced.
        self.after(50, self.draw)
