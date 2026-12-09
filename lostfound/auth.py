"""User registration and login."""

import hashlib
import hmac
import re
import secrets
from dataclasses import dataclass

from . import config
from .errors import AppError

HASH_ITERATIONS = 600_000
EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True)
class User:
    id: int
    name: str
    email: str
    is_admin: bool


def _hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), bytes.fromhex(salt), HASH_ITERATIONS
    ).hex()


def _create_user(db, name, email, password, is_admin):
    name = name.strip()
    email = email.strip().lower()
    if not name:
        raise AppError("Please enter your name.")
    if not EMAIL_PATTERN.match(email):
        raise AppError("Please enter a valid email address.")
    if len(password) < config.MIN_PASSWORD_LENGTH:
        raise AppError(
            f"Password must have at least {config.MIN_PASSWORD_LENGTH} characters."
        )
    if db.query_one("SELECT 1 FROM users WHERE email = ?", (email,)):
        raise AppError("An account with this email already exists.")

    salt = secrets.token_hex(16)
    user_id = db.execute(
        "INSERT INTO users (name, email, password_hash, salt, is_admin) "
        "VALUES (?, ?, ?, ?, ?)",
        (name, email, _hash_password(password, salt), salt, int(is_admin)),
    )
    return User(user_id, name, email, is_admin)


def register(db, name, email, password):
    """Create a normal user account."""
    return _create_user(db, name, email, password, is_admin=False)


def has_admin(db):
    return db.query_one("SELECT 1 FROM users WHERE is_admin = 1") is not None


def create_first_admin(db, name, email, password):
    """Create the administrator. Allowed only while no administrator exists."""
    if has_admin(db):
        raise AppError("An administrator account already exists.")
    return _create_user(db, name, email, password, is_admin=True)


def login(db, email, password):
    """Return the user if the email and password are correct."""
    row = db.query_one(
        "SELECT * FROM users WHERE email = ?", (email.strip().lower(),)
    )
    if row is None or not hmac.compare_digest(
        row["password_hash"], _hash_password(password, row["salt"])
    ):
        raise AppError("Incorrect email or password.")
    return User(row["id"], row["name"], row["email"], bool(row["is_admin"]))
