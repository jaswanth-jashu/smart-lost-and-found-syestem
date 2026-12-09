"""Settings shared by the whole application."""

from pathlib import Path

APP_TITLE = "Smart Lost and Found System"

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
DATABASE_NAME = "lostfound.db"
PHOTO_FOLDER = "photos"

CATEGORIES = ["Electronics", "Documents", "Keys", "Bags", "Clothing", "Others"]
KINDS = ["Lost", "Found"]
STATUSES = ["Open", "Resolved", "Closed"]

DATE_FORMAT = "%Y-%m-%d"
MIN_PASSWORD_LENGTH = 8
MAX_PHOTO_BYTES = 5 * 1024 * 1024

# Maximum points each detail adds to a match score (total 100).
NAME_WEIGHT = 40
CATEGORY_WEIGHT = 30
LOCATION_WEIGHT = 20
DESCRIPTION_WEIGHT = 10
MATCH_THRESHOLD = 50
