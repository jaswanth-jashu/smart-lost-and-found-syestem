"""Report management: create, search, update status and contact."""

from datetime import date, datetime

from . import config, matching
from .errors import AppError
from .photos import save_photo

SELECT_ITEMS = (
    "SELECT items.*, users.name AS reporter FROM items "
    "JOIN users ON users.id = items.user_id"
)


def _check_date(text):
    text = text.strip()
    try:
        value = datetime.strptime(text, config.DATE_FORMAT).date()
    except ValueError:
        raise AppError("Enter the date as YYYY-MM-DD, for example 2026-01-31.") from None
    if value > date.today():
        raise AppError("The date cannot be in the future.")
    return value.isoformat()


def add_report(db, user, kind, name, category, description, location,
               event_date, photo_source=None, photo_dir=None):
    """Save a lost or found report. Return (item id, number of possible matches)."""
    name = name.strip()
    description = description.strip()
    location = location.strip()
    if kind not in config.KINDS:
        raise AppError("Unknown report type.")
    if not name:
        raise AppError("Please enter the item name.")
    if category not in config.CATEGORIES:
        raise AppError("Please select a category.")
    if not description:
        raise AppError("Please enter a description.")
    if not location:
        raise AppError("Please enter the location.")
    event_date = _check_date(event_date)

    photo = save_photo(photo_source, photo_dir) if photo_source else None
    item_id = db.execute(
        "INSERT INTO items (user_id, kind, name, category, description, "
        "location, event_date, photo) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (user.id, kind, name, category, description, location, event_date, photo),
    )
    return item_id, matching.save_matches_for(db, item_id)


def get_item(db, user, item_id):
    """Return one report if this user is allowed to see it."""
    row = db.query_one(f"{SELECT_ITEMS} WHERE items.id = ?", (item_id,))
    if row is None or (
        row["is_hidden"] and not user.is_admin and row["user_id"] != user.id
    ):
        raise AppError("This report is not available.")
    return row


def _contains(text):
    """Build a LIKE pattern in which % and _ are treated as normal characters."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search(db, user, keyword="", kind=None, category=None, location="",
           date_from="", date_to="", status=None):
    """Find reports. Empty or None filters are ignored."""
    conditions, params = [], []
    if not user.is_admin:
        conditions.append("items.is_hidden = 0")
    if keyword.strip():
        columns = ("items.name", "items.description", "items.category", "items.location")
        conditions.append(
            "(" + " OR ".join(f"{c} LIKE ? ESCAPE '\\'" for c in columns) + ")"
        )
        params += [_contains(keyword.strip())] * len(columns)
    for column, value in (("kind", kind), ("category", category), ("status", status)):
        if value:
            conditions.append(f"items.{column} = ?")
            params.append(value)
    if location.strip():
        conditions.append("items.location LIKE ? ESCAPE '\\'")
        params.append(_contains(location.strip()))
    if date_from.strip():
        conditions.append("items.event_date >= ?")
        params.append(_check_date(date_from))
    if date_to.strip():
        conditions.append("items.event_date <= ?")
        params.append(_check_date(date_to))

    sql = SELECT_ITEMS
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    sql += " ORDER BY items.event_date DESC, items.id DESC"
    return db.query(sql, params)


def my_reports(db, user):
    return db.query(
        f"{SELECT_ITEMS} WHERE items.user_id = ? ORDER BY items.id DESC", (user.id,)
    )


def set_status(db, user, item_id, status):
    """Change a report's status. Only its owner or an administrator may do this."""
    item = get_item(db, user, item_id)
    if item["user_id"] != user.id and not user.is_admin:
        raise AppError("You can change the status of your own reports only.")
    if status not in config.STATUSES:
        raise AppError("Unknown status.")
    db.execute("UPDATE items SET status = ? WHERE id = ?", (status, item_id))
    if status == "Open":
        # Reports added while this one was closed have not been compared with it.
        matching.save_matches_for(db, item_id)


def set_hidden(db, user, item_id, hidden):
    """Hide an inappropriate report, or show it again (administrator only)."""
    if not user.is_admin:
        raise AppError("Only an administrator can do this.")
    get_item(db, user, item_id)
    db.execute("UPDATE items SET is_hidden = ? WHERE id = ?", (int(hidden), item_id))
    if not hidden:
        matching.save_matches_for(db, item_id)


def request_contact(db, user, item_id):
    """Record a contact request and return the reporter's name and email."""
    item = get_item(db, user, item_id)
    if item["user_id"] == user.id:
        raise AppError("This is your own report.")
    if item["status"] != "Open" or item["is_hidden"]:
        raise AppError("Contact is available for open reports only.")
    db.execute(
        "INSERT OR IGNORE INTO contact_requests (item_id, requester_id) VALUES (?, ?)",
        (item_id, user.id),
    )
    reporter = db.query_one(
        "SELECT name, email FROM users WHERE id = ?", (item["user_id"],)
    )
    return reporter["name"], reporter["email"]


def contact_requests(db, user, item_id):
    """People who asked to contact the reporter (owner or administrator only)."""
    item = get_item(db, user, item_id)
    if item["user_id"] != user.id and not user.is_admin:
        raise AppError("You cannot view these contact requests.")
    return db.query(
        "SELECT users.name, users.email, c.created_at FROM contact_requests c "
        "JOIN users ON users.id = c.requester_id "
        "WHERE c.item_id = ? ORDER BY c.created_at",
        (item_id,),
    )


def statistics(db, user):
    """Numbers shown on the dashboard."""
    row = db.query_one(
        "SELECT "
        "COALESCE(SUM(kind = 'Lost' AND status = 'Open'), 0) AS open_lost, "
        "COALESCE(SUM(kind = 'Found' AND status = 'Open'), 0) AS open_found, "
        "COALESCE(SUM(status = 'Resolved'), 0) AS resolved "
        "FROM items WHERE is_hidden = 0"
    )
    return {
        "Open lost reports": row["open_lost"],
        "Open found reports": row["open_found"],
        "Resolved reports": row["resolved"],
        "Your possible matches": len(matching.list_matches(db, user)),
    }
