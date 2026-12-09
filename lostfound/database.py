"""SQLite database layer."""

import sqlite3
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    salt          TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS items (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id     INTEGER NOT NULL REFERENCES users(id),
    kind        TEXT NOT NULL CHECK (kind IN ('Lost', 'Found')),
    name        TEXT NOT NULL,
    category    TEXT NOT NULL,
    description TEXT NOT NULL,
    location    TEXT NOT NULL,
    event_date  TEXT NOT NULL,
    photo       TEXT,
    status      TEXT NOT NULL DEFAULT 'Open'
                CHECK (status IN ('Open', 'Resolved', 'Closed')),
    is_hidden   INTEGER NOT NULL DEFAULT 0,
    created_at  TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS matches (
    lost_id  INTEGER NOT NULL REFERENCES items(id),
    found_id INTEGER NOT NULL REFERENCES items(id),
    score    INTEGER NOT NULL,
    PRIMARY KEY (lost_id, found_id)
);

CREATE TABLE IF NOT EXISTS contact_requests (
    item_id      INTEGER NOT NULL REFERENCES items(id),
    requester_id INTEGER NOT NULL REFERENCES users(id),
    created_at   TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    PRIMARY KEY (item_id, requester_id)
);
"""


class Database:
    """A small wrapper around one SQLite connection."""

    def __init__(self, path):
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA foreign_keys = ON")
        self.connection.executescript(SCHEMA)

    def query(self, sql, params=()):
        """Return all rows of a SELECT statement."""
        return self.connection.execute(sql, params).fetchall()

    def query_one(self, sql, params=()):
        """Return the first row of a SELECT statement, or None."""
        return self.connection.execute(sql, params).fetchone()

    def execute(self, sql, params=()):
        """Run a statement that changes data, save it, and return the new row id."""
        with self.connection:
            return self.connection.execute(sql, params).lastrowid

    def close(self):
        self.connection.close()
