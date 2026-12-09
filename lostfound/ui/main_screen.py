"""The screen shown after login: a side menu and the selected page."""

import customtkinter as ctk

from . import pages


class MainScreen(ctk.CTkFrame):
    def __init__(self, app):
        super().__init__(app, fg_color="#f5f7fb", corner_radius=0)
        self.app = app
        self.page = None
        self.current = None

        menu = ctk.CTkFrame(self, fg_color="#1a3d6d", corner_radius=0, width=210)
        menu.pack(side="left", fill="y")
        menu.pack_propagate(False)

        role = "Administrator" if app.user.is_admin else "User"
        ctk.CTkLabel(
            menu, text=f"{app.user.name}\n{role}", text_color="white",
            font=ctk.CTkFont(size=15, weight="bold"), wraplength=180,
        ).pack(pady=(24, 20), padx=12)

        entries = [
            ("Dashboard", pages.DashboardPage),
            ("Report Lost Item", pages.LostFormPage),
            ("Report Found Item", pages.FoundFormPage),
            ("Search", pages.SearchPage),
            ("My Reports", pages.MyReportsPage),
            ("Possible Matches", pages.MatchesPage),
        ]
        if app.user.is_admin:
            entries.append(("Admin Dashboard", pages.AdminPage))

        self.buttons = {}
        for text, page_class in entries:
            button = ctk.CTkButton(
                menu, text=text, anchor="w", fg_color="transparent",
                hover_color="#25558c",
                command=lambda target=page_class: self.show_page(target),
            )
            button.pack(fill="x", padx=12, pady=3)
            self.buttons[page_class] = button

        ctk.CTkButton(
            menu, text="Log out", fg_color="#8b2f3c", hover_color="#6f2530",
            command=app.sign_out,
        ).pack(side="bottom", fill="x", padx=12, pady=20)

        self.content = ctk.CTkFrame(self, fg_color="transparent")
        self.content.pack(side="left", fill="both", expand=True, padx=24, pady=20)
        self.show_page(pages.DashboardPage)

    def show_page(self, page_class):
        if self.page is not None:
            self.page.destroy()
        for key, button in self.buttons.items():
            button.configure(fg_color="#25558c" if key is page_class else "transparent")
        self.current = page_class
        self.page = page_class(self.content, self)
        self.page.pack(fill="both", expand=True)

    def refresh(self):
        self.page.refresh()
