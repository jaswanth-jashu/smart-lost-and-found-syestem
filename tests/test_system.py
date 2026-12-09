"""Tests for the application logic. Run: python -m unittest -v"""

import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

from lostfound import auth, items, matching
from lostfound.database import Database
from lostfound.errors import AppError

PASSWORD = "password123"


def days_ago(number):
    return (date.today() - timedelta(days=number)).isoformat()


class BaseTest(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.addCleanup(self.db.close)
        self.admin = auth.create_first_admin(self.db, "Admin", "admin@x.com", PASSWORD)
        self.asha = auth.register(self.db, "Asha", "asha@x.com", PASSWORD)
        self.ravi = auth.register(self.db, "Ravi", "ravi@x.com", PASSWORD)

    def add(self, user, kind, **changes):
        details = {
            "name": "Black wallet",
            "category": "Others",
            "description": "Leather wallet with a college ID card",
            "location": "Central Library",
            "event_date": days_ago(2),
        }
        details.update(changes)
        return items.add_report(self.db, user, kind, **details)


class AccountTests(BaseTest):
    def test_login_with_correct_password(self):
        user = auth.login(self.db, " ASHA@x.com ", PASSWORD)
        self.assertEqual(user, self.asha)

    def test_login_with_wrong_password_is_rejected(self):
        with self.assertRaises(AppError):
            auth.login(self.db, "asha@x.com", "wrong-password")

    def test_password_is_not_stored_as_plain_text(self):
        row = self.db.query_one("SELECT * FROM users WHERE id = ?", (self.asha.id,))
        self.assertNotIn(PASSWORD, tuple(row))

    def test_duplicate_email_is_rejected(self):
        with self.assertRaises(AppError):
            auth.register(self.db, "Other", "Asha@x.com", PASSWORD)

    def test_invalid_details_are_rejected(self):
        for name, email, password in (
            ("", "a@x.com", PASSWORD),
            ("A", "not-an-email", PASSWORD),
            ("A", "a@x.com", "short"),
        ):
            with self.subTest(email=email, password=password):
                with self.assertRaises(AppError):
                    auth.register(self.db, name, email, password)

    def test_only_one_first_administrator(self):
        with self.assertRaises(AppError):
            auth.create_first_admin(self.db, "B", "b@x.com", PASSWORD)


class ReportTests(BaseTest):
    def test_required_fields_and_dates_are_checked(self):
        tomorrow = (date.today() + timedelta(days=1)).isoformat()
        for changes in (
            {"name": " "},
            {"category": "Select category"},
            {"description": "\n"},
            {"location": ""},
            {"event_date": "31-01-2026"},
            {"event_date": tomorrow},
        ):
            with self.subTest(changes=changes):
                with self.assertRaises(AppError):
                    self.add(self.asha, "Lost", **changes)

    def test_search_filters(self):
        self.add(self.asha, "Lost")
        self.add(self.ravi, "Found", name="Car keys", category="Keys",
                 description="Two keys on a ring", location="Parking area",
                 event_date=days_ago(10))

        def names(**filters):
            return [row["name"] for row in items.search(self.db, self.asha, **filters)]

        self.assertEqual(names(keyword="leather"), ["Black wallet"])
        self.assertEqual(names(category="Keys"), ["Car keys"])
        self.assertEqual(names(location="library"), ["Black wallet"])
        self.assertEqual(names(kind="Found"), ["Car keys"])
        self.assertEqual(names(date_from=days_ago(5)), ["Black wallet"])
        self.assertEqual(names(date_to=days_ago(5)), ["Car keys"])
        self.assertEqual(names(keyword="%"), [])
        self.assertEqual(names(keyword="' OR 1=1 --"), [])

    def test_only_owner_or_admin_can_change_status(self):
        item_id, _ = self.add(self.asha, "Lost")
        with self.assertRaises(AppError):
            items.set_status(self.db, self.ravi, item_id, "Closed")
        items.set_status(self.db, self.asha, item_id, "Resolved")
        items.set_status(self.db, self.admin, item_id, "Closed")
        self.assertEqual(items.get_item(self.db, self.asha, item_id)["status"], "Closed")

    def test_hidden_reports(self):
        item_id, _ = self.add(self.asha, "Lost")
        with self.assertRaises(AppError):
            items.set_hidden(self.db, self.asha, item_id, True)
        items.set_hidden(self.db, self.admin, item_id, True)
        self.assertEqual(items.search(self.db, self.ravi), [])
        with self.assertRaises(AppError):
            items.get_item(self.db, self.ravi, item_id)
        with self.assertRaises(AppError):
            items.request_contact(self.db, self.ravi, item_id)
        self.assertEqual(len(items.my_reports(self.db, self.asha)), 1)

    def test_contact_request(self):
        item_id, _ = self.add(self.asha, "Lost")
        self.assertEqual(
            items.request_contact(self.db, self.ravi, item_id), ("Asha", "asha@x.com")
        )
        items.request_contact(self.db, self.ravi, item_id)
        requests = items.contact_requests(self.db, self.asha, item_id)
        self.assertEqual([row["name"] for row in requests], ["Ravi"])
        with self.assertRaises(AppError):
            items.contact_requests(self.db, self.ravi, item_id)
        with self.assertRaises(AppError):
            items.request_contact(self.db, self.asha, item_id)

    def test_photo_is_saved(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "photo.png"
            Image.new("RGBA", (2000, 1000), (255, 0, 0, 128)).save(source)
            item_id, _ = self.add(self.asha, "Lost", photo_source=source,
                                  photo_dir=Path(folder) / "photos")
            name = items.get_item(self.db, self.asha, item_id)["photo"]
            with Image.open(Path(folder) / "photos" / name) as saved:
                self.assertEqual(saved.size, (1200, 600))

    def test_file_that_is_not_an_image_is_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "fake.jpg"
            source.write_text("not a picture")
            with self.assertRaises(AppError):
                self.add(self.asha, "Lost", photo_source=source, photo_dir=folder)
        self.assertEqual(items.my_reports(self.db, self.asha), [])


class MatchingTests(BaseTest):
    def test_similar_reports_match(self):
        self.add(self.asha, "Lost")
        _, count = self.add(self.ravi, "Found", name="Wallet", location="Library",
                            event_date=days_ago(1))
        self.assertEqual(count, 1)
        self.assertEqual(len(matching.list_matches(self.db, self.asha)), 1)

    def test_identical_details_score_100(self):
        self.add(self.asha, "Lost")
        self.add(self.ravi, "Found")
        self.assertEqual(matching.list_matches(self.db, self.asha)[0]["score"], 100)

    def test_different_items_in_the_same_place_do_not_match(self):
        self.add(self.asha, "Lost", name="Laptop", category="Electronics",
                 description="Silver Dell laptop")
        _, count = self.add(self.ravi, "Found", name="Earphones",
                            category="Electronics", description="White wired earphones")
        self.assertEqual(count, 0)

    def test_item_found_before_it_was_lost_does_not_match(self):
        self.add(self.asha, "Lost", event_date=days_ago(1))
        _, count = self.add(self.ravi, "Found", event_date=days_ago(5))
        self.assertEqual(count, 0)

    def test_small_spelling_differences(self):
        self.assertEqual(matching.text_similarity("key", "keys"), 1.0)
        self.assertGreater(matching.text_similarity("headphones", "head phones"), 0.8)
        self.assertEqual(matching.text_similarity("laptop", "wallet"), 0.0)

    def test_resolved_reports_leave_the_match_list(self):
        lost_id, _ = self.add(self.asha, "Lost")
        self.add(self.ravi, "Found")
        items.set_status(self.db, self.asha, lost_id, "Resolved")
        self.assertEqual(matching.list_matches(self.db, self.asha), [])

    def test_reopened_report_is_matched_again(self):
        lost_id, _ = self.add(self.asha, "Lost")
        items.set_status(self.db, self.asha, lost_id, "Closed")
        self.add(self.ravi, "Found")
        items.set_status(self.db, self.asha, lost_id, "Open")
        self.assertEqual(len(matching.list_matches(self.db, self.asha)), 1)

    def test_users_see_only_their_own_matches(self):
        self.add(self.asha, "Lost")
        self.add(self.ravi, "Found")
        other = auth.register(self.db, "Meena", "meena@x.com", PASSWORD)
        self.assertEqual(matching.list_matches(self.db, other), [])
        self.assertEqual(len(matching.list_matches(self.db, self.admin)), 1)
        self.assertEqual(items.statistics(self.db, other)["Open lost reports"], 1)


if __name__ == "__main__":
    unittest.main()
