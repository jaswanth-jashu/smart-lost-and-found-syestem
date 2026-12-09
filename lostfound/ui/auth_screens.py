"""Login, registration and first-run administrator screens."""

import customtkinter as ctk

from .. import auth, config
from ..errors import AppError
from .widgets import MUTED_COLOR, labelled_entry, title


class _CardScreen(ctk.CTkFrame):
    """A screen with a single centred card."""

    heading = ""
    note = ""

    def __init__(self, app):
        super().__init__(app, fg_color="#e8f0fb", corner_radius=0)
        self.app = app
        card = ctk.CTkFrame(self, fg_color="white")
        card.place(relx=0.5, rely=0.5, anchor="center")
        self.body = ctk.CTkFrame(card, fg_color="transparent")
        self.body.pack(padx=40, pady=28)
        title(self.body, self.heading)
        if self.note:
            ctk.CTkLabel(
                self.body, text=self.note, text_color=MUTED_COLOR,
                wraplength=320, justify="left",
            ).pack(anchor="w")
        self.build()

    def build(self):
        raise NotImplementedError

    def button(self, text, command):
        ctk.CTkButton(self.body, text=text, width=320, command=command).pack(pady=(18, 0))

    def link(self, text, command):
        ctk.CTkButton(
            self.body, text=text, width=320, command=command,
            fg_color="transparent", text_color="#25558c", hover_color="#e8f0fb",
        ).pack(pady=(8, 0))


class LoginScreen(_CardScreen):
    heading = "Smart Lost and Found"
    note = "Log in to report and search for items."

    def build(self):
        self.email = labelled_entry(self.body, "Email")
        self.password = labelled_entry(self.body, "Password", secret=True)
        self.password.bind("<Return>", lambda _event: self.submit())
        self.button("Log in", self.submit)
        self.link("Create a new account", lambda: self.app.show_screen(RegisterScreen))

    def submit(self):
        user = auth.login(self.app.db, self.email.get(), self.password.get())
        self.app.sign_in(user)


class _NewAccountScreen(_CardScreen):
    button_text = "Create account"

    def build(self):
        self.name = labelled_entry(self.body, "Name")
        self.email = labelled_entry(self.body, "Email")
        self.password = labelled_entry(
            self.body,
            f"Password (at least {config.MIN_PASSWORD_LENGTH} characters)",
            secret=True,
        )
        self.confirm = labelled_entry(self.body, "Confirm password", secret=True)
        self.confirm.bind("<Return>", lambda _event: self.submit())
        self.button(self.button_text, self.submit)

    def create(self, name, email, password):
        raise NotImplementedError

    def submit(self):
        if self.password.get() != self.confirm.get():
            raise AppError("The two passwords do not match.")
        user = self.create(self.name.get(), self.email.get(), self.password.get())
        self.app.sign_in(user)


class RegisterScreen(_NewAccountScreen):
    heading = "Create account"
    note = "Your email is shown to a user only when they ask to contact you."

    def build(self):
        super().build()
        self.link("Back to log in", lambda: self.app.show_screen(LoginScreen))

    def create(self, name, email, password):
        return auth.register(self.app.db, name, email, password)


class AdminSetupScreen(_NewAccountScreen):
    heading = "First-time setup"
    note = "Create the administrator account. This screen appears only once."
    button_text = "Create administrator"

    def create(self, name, email, password):
        return auth.create_first_admin(self.app.db, name, email, password)
