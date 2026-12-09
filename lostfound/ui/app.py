"""The main application window."""

from pathlib import Path
from tkinter import messagebox

import customtkinter as ctk

from .. import auth, config
from ..database import Database
from ..errors import AppError
from .auth_screens import AdminSetupScreen, LoginScreen
from .main_screen import MainScreen
from .widgets import style_tables


class App(ctk.CTk):
    def __init__(self, data_dir=config.DATA_DIR):
        ctk.set_appearance_mode("light")
        ctk.set_default_color_theme("blue")
        super().__init__()
        self.title(config.APP_TITLE)
        self.geometry("1050x680")
        self.minsize(900, 600)

        data_dir = Path(data_dir)
        self.photo_dir = data_dir / config.PHOTO_FOLDER
        self.db = Database(data_dir / config.DATABASE_NAME)
        self.user = None
        self.screen = None
        style_tables(self)
        self.protocol("WM_DELETE_WINDOW", self.close)

        if auth.has_admin(self.db):
            self.show_screen(LoginScreen)
        else:
            self.show_screen(AdminSetupScreen)

    def show_screen(self, screen_class):
        if self.screen is not None:
            self.screen.destroy()
        self.screen = screen_class(self)
        self.screen.pack(fill="both", expand=True)

    def sign_in(self, user):
        self.user = user
        self.show_screen(MainScreen)

    def sign_out(self):
        self.user = None
        self.show_screen(LoginScreen)

    def report_callback_exception(self, exc_type, error, traceback):
        """Tkinter calls this for any error raised inside a button or event."""
        if isinstance(error, AppError):
            messagebox.showwarning(config.APP_TITLE, str(error), parent=self.focus_window())
            return
        super().report_callback_exception(exc_type, error, traceback)
        messagebox.showerror(
            config.APP_TITLE, f"Something went wrong:\n{error}", parent=self.focus_window()
        )

    def focus_window(self):
        """The window that error messages should appear over."""
        grabbed = self.grab_current()
        return grabbed if grabbed is not None else self

    def close(self):
        self.db.close()
        self.destroy()
