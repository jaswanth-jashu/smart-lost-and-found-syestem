"""Smart matching between lost and found reports.

A match is only a suggestion. It is not proof of ownership.
"""

import re
from difflib import SequenceMatcher

from . import config

IGNORED_WORDS = {
    "a", "an", "and", "at", "for", "found", "i", "in", "is", "it", "item",
    "lost", "my", "near", "of", "on", "the", "to", "was", "with",
}
SAME_WORD_RATIO = 0.8


def _words(text):
    return {
        word
        for word in re.findall(r"[^\W_]+", text.lower())
        if word not in IGNORED_WORDS
    }


def _ratio(first, second):
    return SequenceMatcher(None, first, second).ratio()


def text_similarity(first, second):
    """Compare two texts and return a value from 0.0 (different) to 1.0 (same).

    It counts the words of the shorter text that also appear in the longer one,
    allowing small spelling differences such as "key" and "keys".
    """
    first_words, second_words = _words(first), _words(second)
    if not first_words or not second_words:
        return 0.0
    shorter, longer = sorted((first_words, second_words), key=len)
    shared = sum(
        1
        for word in shorter
        if any(_ratio(word, other) >= SAME_WORD_RATIO for other in longer)
    )
    word_score = shared / len(shorter)

    # Handles joined and split words, such as "headphones" and "head phones".
    joined_score = _ratio("".join(sorted(first_words)), "".join(sorted(second_words)))
    if joined_score < SAME_WORD_RATIO:
        joined_score = 0.0
    return max(word_score, joined_score)


def match_score(lost, found):
    """Return a score from 0 to 100 for a lost report and a found report."""
    # An item cannot be found before it was lost.
    if found["event_date"] < lost["event_date"]:
        return 0

    name = text_similarity(lost["name"], found["name"])
    description = text_similarity(lost["description"], found["description"])
    # The same category and place alone do not make two items alike.
    if name == 0 and description < 0.5:
        return 0

    score = name * config.NAME_WEIGHT
    if lost["category"] == found["category"]:
        score += config.CATEGORY_WEIGHT
    score += text_similarity(lost["location"], found["location"]) * config.LOCATION_WEIGHT
    score += description * config.DESCRIPTION_WEIGHT
    return round(score)


def save_matches_for(db, item_id):
    """Compare one report with all opposite reports and store the good matches."""
    item = db.query_one("SELECT * FROM items WHERE id = ?", (item_id,))
    opposite = "Found" if item["kind"] == "Lost" else "Lost"
    count = 0
    for other in db.query(
        "SELECT * FROM items WHERE kind = ? AND status = 'Open' AND is_hidden = 0",
        (opposite,),
    ):
        lost, found = (item, other) if item["kind"] == "Lost" else (other, item)
        score = match_score(lost, found)
        if score >= config.MATCH_THRESHOLD:
            db.execute(
                "INSERT OR REPLACE INTO matches (lost_id, found_id, score) "
                "VALUES (?, ?, ?)",
                (lost["id"], found["id"], score),
            )
            count += 1
    return count


def list_matches(db, user):
    """Matches between open reports. Users see only those involving their reports."""
    sql = """
        SELECT m.score, m.lost_id, m.found_id,
               l.name AS lost_name, l.location AS lost_location,
               f.name AS found_name, f.location AS found_location
        FROM matches m
        JOIN items l ON l.id = m.lost_id
        JOIN items f ON f.id = m.found_id
        WHERE l.status = 'Open' AND f.status = 'Open'
          AND l.is_hidden = 0 AND f.is_hidden = 0
    """
    params = ()
    if not user.is_admin:
        sql += " AND (l.user_id = ? OR f.user_id = ?)"
        params = (user.id, user.id)
    sql += " ORDER BY m.score DESC, m.lost_id DESC"
    return db.query(sql, params)
