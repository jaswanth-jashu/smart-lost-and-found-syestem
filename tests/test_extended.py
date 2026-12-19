"""Extended tests: validation, security, permissions, matching quality, performance."""

import io
import re
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path

from PIL import Image

from lostfound import auth, config, items, matching
from lostfound.database import Database
from lostfound.errors import AppError
from web.app import create_app

TODAY = date.today().isoformat()
YESTERDAY = (date.today() - timedelta(days=1)).isoformat()


class LogicBase(unittest.TestCase):
    def setUp(self):
        self.db = Database(":memory:")
        self.tmp = tempfile.TemporaryDirectory()
        self.photos = Path(self.tmp.name)
        self.admin = auth.create_first_admin(self.db, "Admin", "admin@x.com", "password1")
        self.alice = auth.register(self.db, "Alice", "alice@x.com", "password1")
        self.bob = auth.register(self.db, "Bob", "bob@x.com", "password1")

    def tearDown(self):
        self.db.close()
        self.tmp.cleanup()

    def add(self, user, kind, name="Wallet", cat="Others", desc="black leather",
            loc="Library", day=YESTERDAY, photo=None):
        return items.add_report(self.db, user, kind, name, cat, desc, loc, day,
                                photo, self.photos)


class AuthTests(LogicBase):
    def test_password_not_stored_plain(self):
        row = self.db.query_one("SELECT * FROM users WHERE email='alice@x.com'")
        self.assertNotIn("password1", row["password_hash"])
        self.assertEqual(len(row["salt"]), 32)

    def test_same_password_different_hash(self):
        a = self.db.query_one("SELECT password_hash FROM users WHERE email='alice@x.com'")
        b = self.db.query_one("SELECT password_hash FROM users WHERE email='bob@x.com'")
        self.assertNotEqual(a[0], b[0])

    def test_short_password_rejected(self):
        with self.assertRaises(AppError):
            auth.register(self.db, "C", "c@x.com", "short")

    def test_bad_emails_rejected(self):
        for bad in ["", "abc", "a@b", "a b@c.com", "@x.com", "a@.com "]:
            with self.assertRaises(AppError, msg=bad):
                auth.register(self.db, "C", bad, "password1")

    def test_duplicate_email_case_insensitive(self):
        with self.assertRaises(AppError):
            auth.register(self.db, "X", "ALICE@X.COM", "password1")

    def test_login_case_insensitive_email_and_whitespace(self):
        self.assertEqual(auth.login(self.db, "  Alice@X.com ", "password1").id, self.alice.id)

    def test_wrong_password_and_unknown_user_same_message(self):
        msgs = set()
        for email, pw in [("alice@x.com", "wrongpass1"), ("nobody@x.com", "password1")]:
            with self.assertRaises(AppError) as c:
                auth.login(self.db, email, pw)
            msgs.add(str(c.exception))
        self.assertEqual(len(msgs), 1)  # does not reveal which emails exist

    def test_second_admin_blocked(self):
        with self.assertRaises(AppError):
            auth.create_first_admin(self.db, "Z", "z@x.com", "password1")

    def test_normal_user_not_admin(self):
        self.assertFalse(self.alice.is_admin)

    def test_empty_name_rejected(self):
        with self.assertRaises(AppError):
            auth.register(self.db, "   ", "d@x.com", "password1")

    def test_sql_injection_in_login(self):
        with self.assertRaises(AppError):
            auth.login(self.db, "' OR 1=1 --", "x")
        with self.assertRaises(AppError):
            auth.login(self.db, "alice@x.com", "' OR '1'='1")


class ReportValidationTests(LogicBase):
    def test_valid_report(self):
        item_id, _ = self.add(self.alice, "Lost")
        self.assertEqual(items.get_item(self.db, self.alice, item_id)["status"], "Open")

    def test_missing_fields(self):
        for field in ("name", "description", "location"):
            kw = dict(name="W", desc="d", loc="L")
            kw["desc" if field == "description" else "loc" if field == "location" else field] = "  "
            with self.assertRaises(AppError, msg=field):
                self.add(self.alice, "Lost", **kw)

    def test_bad_category_and_kind(self):
        with self.assertRaises(AppError):
            self.add(self.alice, "Lost", cat="Weapons")
        with self.assertRaises(AppError):
            self.add(self.alice, "Stolen")

    def test_date_rules(self):
        for bad in ["", "31-01-2026", "2026/01/31", "2026-13-01", "yesterday",
                    (date.today() + timedelta(days=1)).isoformat()]:
            with self.assertRaises(AppError, msg=bad):
                self.add(self.alice, "Lost", day=bad)
        self.add(self.alice, "Lost", day=TODAY)  # today is allowed

    def test_unicode_and_long_text(self):
        self.add(self.alice, "Lost", name="பணப்பை 👛", desc="x" * 900, loc="Café Ñandú")

    def test_html_stored_raw_but_escaped_in_pages(self):
        self.add(self.alice, "Lost", name="<script>alert(1)</script>")
        self.assertEqual(
            self.db.query_one("SELECT name FROM items")["name"], "<script>alert(1)</script>")


class SearchTests(LogicBase):
    def setUp(self):
        super().setUp()
        self.add(self.alice, "Lost", "Blue backpack", "Bags", "blue bag with laptop", "Canteen", "2026-01-10")
        self.add(self.bob, "Found", "House keys", "Keys", "three keys red ring", "Parking", "2026-02-10")
        self.add(self.bob, "Lost", "Phone", "Electronics", "black phone", "Library", "2026-03-10")

    def n(self, **kw):
        return len(items.search(self.db, self.alice, **kw))

    def test_no_filter_returns_all(self):
        self.assertEqual(self.n(), 3)

    def test_keyword_matches_any_column(self):
        self.assertEqual(self.n(keyword="backpack"), 1)
        self.assertEqual(self.n(keyword="canteen"), 1)
        self.assertEqual(self.n(keyword="KEYS"), 1)

    def test_filters(self):
        self.assertEqual(self.n(kind="Lost"), 2)
        self.assertEqual(self.n(category="Keys"), 1)
        self.assertEqual(self.n(location="lib"), 1)
        self.assertEqual(self.n(status="Resolved"), 0)

    def test_date_range(self):
        self.assertEqual(self.n(date_from="2026-02-01", date_to="2026-02-28"), 1)
        self.assertEqual(self.n(date_from="2026-02-01"), 2)

    def test_combined(self):
        self.assertEqual(self.n(kind="Lost", location="library"), 1)
        self.assertEqual(self.n(kind="Found", location="library"), 0)

    def test_wildcards_and_injection_are_literal(self):
        self.assertEqual(self.n(keyword="%"), 0)
        self.assertEqual(self.n(keyword="_"), 0)
        self.assertEqual(self.n(keyword="'; DROP TABLE items; --"), 0)
        self.assertEqual(self.n(), 3)

    def test_bad_date_filter(self):
        with self.assertRaises(AppError):
            self.n(date_from="nope")

    def test_newest_first(self):
        dates = [r["event_date"] for r in items.search(self.db, self.alice)]
        self.assertEqual(dates, sorted(dates, reverse=True))


class PermissionTests(LogicBase):
    def test_only_owner_or_admin_change_status(self):
        i, _ = self.add(self.alice, "Lost")
        with self.assertRaises(AppError):
            items.set_status(self.db, self.bob, i, "Resolved")
        items.set_status(self.db, self.alice, i, "Resolved")
        items.set_status(self.db, self.admin, i, "Closed")
        self.assertEqual(items.get_item(self.db, self.alice, i)["status"], "Closed")

    def test_invalid_status(self):
        i, _ = self.add(self.alice, "Lost")
        with self.assertRaises(AppError):
            items.set_status(self.db, self.alice, i, "Deleted")

    def test_hide_is_admin_only_and_invisible_to_others(self):
        i, _ = self.add(self.alice, "Lost")
        with self.assertRaises(AppError):
            items.set_hidden(self.db, self.alice, i, True)
        items.set_hidden(self.db, self.admin, i, True)
        with self.assertRaises(AppError):
            items.get_item(self.db, self.bob, i)
        self.assertEqual(len(items.search(self.db, self.bob)), 0)
        self.assertEqual(len(items.search(self.db, self.admin)), 1)
        items.get_item(self.db, self.alice, i)  # owner can still see it
        items.set_hidden(self.db, self.admin, i, False)
        self.assertEqual(len(items.search(self.db, self.bob)), 1)

    def test_contact_rules(self):
        i, _ = self.add(self.alice, "Lost")
        with self.assertRaises(AppError):
            items.request_contact(self.db, self.alice, i)  # own report
        name, email = items.request_contact(self.db, self.bob, i)
        self.assertEqual(email, "alice@x.com")
        items.request_contact(self.db, self.bob, i)  # repeat is harmless
        self.assertEqual(len(items.contact_requests(self.db, self.alice, i)), 1)
        with self.assertRaises(AppError):
            items.contact_requests(self.db, self.bob, i)  # not the owner
        items.set_status(self.db, self.alice, i, "Resolved")
        with self.assertRaises(AppError):
            items.request_contact(self.db, self.bob, i)  # closed

    def test_missing_item(self):
        with self.assertRaises(AppError):
            items.get_item(self.db, self.alice, 9999)


class MatchingQualityTests(LogicBase):
    def pair(self, lost, found):
        l = dict(name=lost[0], category=lost[1], description=lost[2], location=lost[3], event_date="2026-01-01")
        f = dict(name=found[0], category=found[1], description=found[2], location=found[3], event_date="2026-01-02")
        return matching.match_score(l, f)

    def test_should_match(self):
        cases = [
            (("Black wallet", "Others", "black leather wallet with cards", "Library"),
             ("Wallet", "Others", "leather wallet black", "Library")),
            (("House keys", "Keys", "three keys red ring", "Canteen"),
             ("Key bunch", "Keys", "keys on a red ring", "Canteen")),
            (("Headphones", "Electronics", "white wireless", "Bus stop"),
             ("Head phones", "Electronics", "wireless white", "Bus stop")),
        ]
        for lost, found in cases:
            self.assertGreaterEqual(self.pair(lost, found), config.MATCH_THRESHOLD, lost[0])

    def test_should_not_match(self):
        cases = [
            (("Black wallet", "Others", "leather wallet", "Library"),
             ("Umbrella", "Others", "red umbrella", "Library")),
            (("Laptop", "Electronics", "dell laptop", "Lab"),
             ("Passport", "Documents", "indian passport", "Gate")),
        ]
        for lost, found in cases:
            self.assertLess(self.pair(lost, found), config.MATCH_THRESHOLD, lost[0])

    def test_found_before_lost_never_matches(self):
        l = dict(name="Wallet", category="Others", description="black", location="Lib", event_date="2026-05-02")
        f = dict(name="Wallet", category="Others", description="black", location="Lib", event_date="2026-05-01")
        self.assertEqual(matching.match_score(l, f), 0)

    def test_identical_reports_score_100(self):
        s = self.pair(("Wallet", "Others", "black", "Library"), ("Wallet", "Others", "black", "Library"))
        self.assertEqual(s, 100)

    def test_known_gap_synonyms(self):
        """Documented limitation: 'mobile' vs 'phone' is not understood."""
        s = self.pair(("Mobile", "Electronics", "black", "Lab"), ("Phone", "Electronics", "silver", "Lab"))
        self.assertLess(s, config.MATCH_THRESHOLD)

    def test_matches_visible_only_to_participants(self):
        self.add(self.alice, "Lost")
        self.add(self.bob, "Found")
        carol = auth.register(self.db, "Carol", "carol@x.com", "password1")
        self.assertEqual(len(matching.list_matches(self.db, self.alice)), 1)
        self.assertEqual(len(matching.list_matches(self.db, self.bob)), 1)
        self.assertEqual(len(matching.list_matches(self.db, carol)), 0)
        self.assertEqual(len(matching.list_matches(self.db, self.admin)), 1)

    def test_resolved_items_leave_match_list_and_return_when_reopened(self):
        l, _ = self.add(self.alice, "Lost")
        self.add(self.bob, "Found")
        items.set_status(self.db, self.alice, l, "Resolved")
        self.assertEqual(len(matching.list_matches(self.db, self.bob)), 0)
        items.set_status(self.db, self.alice, l, "Open")
        self.assertEqual(len(matching.list_matches(self.db, self.bob)), 1)

    def test_hidden_items_not_matched(self):
        l, _ = self.add(self.alice, "Lost")
        f, _ = self.add(self.bob, "Found")
        items.set_hidden(self.db, self.admin, f, True)
        self.assertEqual(len(matching.list_matches(self.db, self.alice)), 0)


class PhotoTests(LogicBase):
    def png(self, name="a.png", size=(50, 40), mode="RGBA"):
        path = self.photos / name
        Image.new(mode, size, (255, 0, 0, 128) if mode == "RGBA" else "red").save(path)
        return path

    def test_valid_photo_saved_as_jpeg_and_rescaled(self):
        path = self.png(size=(3000, 2000))
        i, _ = self.add(self.alice, "Lost", photo=path)
        saved = self.photos / items.get_item(self.db, self.alice, i)["photo"]
        with Image.open(saved) as im:
            self.assertEqual(im.format, "JPEG")
            self.assertLessEqual(max(im.size), 1200)

    def test_not_an_image(self):
        bad = self.photos / "x.png"
        bad.write_text("not an image")
        with self.assertRaises(AppError):
            self.add(self.alice, "Lost", photo=bad)

    def test_too_big(self):
        big = self.photos / "big.jpg"
        big.write_bytes(b"0" * (config.MAX_PHOTO_BYTES + 1))
        with self.assertRaises(AppError):
            self.add(self.alice, "Lost", photo=big)

    def test_missing_file(self):
        with self.assertRaises(AppError):
            self.add(self.alice, "Lost", photo=self.photos / "ghost.png")

    def test_failed_photo_does_not_create_report(self):
        bad = self.photos / "x.png"
        bad.write_text("nope")
        with self.assertRaises(AppError):
            self.add(self.alice, "Lost", photo=bad)
        self.assertEqual(self.db.query_one("SELECT COUNT(*) c FROM items")["c"], 0)


class PerformanceTests(LogicBase):
    def test_500_reports_load_and_search_fast(self):
        t = time.time()
        for n in range(250):
            self.add(self.alice, "Lost", f"Item {n} bag", "Bags", f"colour {n % 7} bag", f"Block {n % 10}")
        for n in range(250):
            self.add(self.bob, "Found", f"Item {n} bag", "Bags", f"colour {n % 7} bag", f"Block {n % 10}")
        insert_time = time.time() - t
        t = time.time()
        found = items.search(self.db, self.alice, keyword="bag")
        search_time = time.time() - t
        self.assertEqual(len(found), 500)
        self.assertLess(search_time, 1.0)
        print(f"\n[perf] 500 reports inserted with matching in {insert_time:.1f}s; search {search_time*1000:.0f} ms")
        self.assertLess(insert_time, 90)


class WebTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(self.tmp.name)
        self.c = self.app.test_client()
        self.d = self.app.test_client()

    def tearDown(self):
        self.tmp.cleanup()

    def tok(self, c, path="/login"):
        return re.search(r'name="csrf" value="(\w+)"',
                         c.get(path, follow_redirects=True).get_data(as_text=True)).group(1)

    def post(self, c, path, **d):
        d["csrf"] = self.tok(c)
        return c.post(path, data=d, follow_redirects=True)

    def boot(self):
        self.post(self.c, "/setup", name="Admin", email="a@x.com", password="password1", confirm="password1")
        self.post(self.d, "/register", name="Dee", email="d@x.com", password="password1", confirm="password1")

    def test_all_pages_render_for_admin(self):
        self.boot()
        self.post(self.d, "/report/lost", name="Wallet", category="Others", description="black",
                  location="Lib", event_date=YESTERDAY)
        for url in ["/", "/search", "/search?keyword=wallet&kind=Lost", "/my", "/matches",
                    "/admin", "/report/lost", "/report/found", "/item/1"]:
            r = self.c.get(url)
            self.assertEqual(r.status_code, 200, url)

    def test_xss_is_escaped(self):
        self.boot()
        self.post(self.d, "/report/lost", name="<script>alert(1)</script>", category="Others",
                  description="<img src=x onerror=alert(1)>", location="L", event_date=YESTERDAY)
        for url in ["/item/1", "/search", "/my", "/admin"]:
            html = self.c.get(url).get_data(as_text=True) if url != "/my" else self.d.get(url).get_data(as_text=True)
            self.assertNotIn("<script>alert(1)</script>", html, url)
            self.assertNotIn("<img src=x", html, url)

    def test_register_mismatched_passwords(self):
        self.boot()
        r = self.post(self.c.application.test_client(), "/register", name="E", email="e@x.com",
                      password="password1", confirm="different1")
        self.assertIn("do not match", r.get_data(as_text=True))

    def test_non_admin_forbidden_everywhere_admin(self):
        self.boot()
        self.assertEqual(self.d.get("/admin").status_code, 403)
        r = self.post(self.d, "/item/1/hide", hidden="1")
        self.assertEqual(r.status_code, 403)

    def test_unauthenticated_redirects(self):
        self.boot()
        anon = self.app.test_client()
        for url in ["/", "/search", "/matches", "/my", "/admin", "/report/lost", "/item/1", "/photo/a.jpg"]:
            self.assertEqual(anon.get(url).status_code, 302, url)

    def test_photo_route_blocks_traversal(self):
        self.boot()
        for name in ["..%2Fsecret_key", "../secret_key", "x.txt", "..\\secret_key"]:
            self.assertIn(self.c.get(f"/photo/{name}").status_code, (404, 308, 400), name)

    def test_logout_ends_session_and_needs_csrf(self):
        self.boot()
        self.assertEqual(self.d.post("/logout").status_code, 400)
        self.post(self.d, "/logout")
        self.assertEqual(self.d.get("/").status_code, 302)

    def test_upload_non_image_rejected_nicely(self):
        self.boot()
        r = self.d.post("/report/lost", data={
            "csrf": self.tok(self.d, "/report/lost"), "name": "W", "category": "Others",
            "description": "d", "location": "L", "event_date": YESTERDAY,
            "photo": (io.BytesIO(b"not an image"), "x.png")}, follow_redirects=True)
        self.assertEqual(r.status_code, 200)
        self.assertIn("not a valid image", r.get_data(as_text=True))

    def test_oversized_upload(self):
        self.boot()
        r = self.d.post("/report/lost", data={
            "csrf": self.tok(self.d, "/report/lost"), "name": "W", "category": "Others",
            "description": "d", "location": "L", "event_date": YESTERDAY,
            "photo": (io.BytesIO(b"0" * (6 * 1024 * 1024)), "x.jpg")}, follow_redirects=True)
        self.assertEqual(r.status_code, 413)

    def test_unknown_report_kind_and_missing_item(self):
        self.boot()
        self.assertEqual(self.d.get("/report/stolen").status_code, 404)
        self.assertEqual(self.d.get("/item/999").status_code, 404)

    def test_form_keeps_values_after_error(self):
        self.boot()
        r = self.post(self.d, "/report/lost", name="Keepme", category="Others", description="d",
                      location="L", event_date="bad-date")
        self.assertIn("Keepme", r.get_data(as_text=True))

    def test_session_cookie_flags(self):
        self.boot()
        cookie = self.c.get_cookie("session")
        self.assertTrue(cookie.http_only)


if __name__ == "__main__":
    unittest.main()
