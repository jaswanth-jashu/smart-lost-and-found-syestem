import io
import re
import tempfile
import unittest

from PIL import Image

from web.app import create_app


class WebFlowTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.app = create_app(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def client(self):
        return self.app.test_client()

    def token(self, c, path="/login"):
        html = c.get(path, follow_redirects=True).get_data(as_text=True)
        return re.search(r'name="csrf" value="(\w+)"', html).group(1)

    def post(self, c, path, **data):
        data["csrf"] = self.token(c)
        return c.post(path, data=data, follow_redirects=True)

    def test_full_process(self):
        admin, owner, finder = self.client(), self.client(), self.client()
        # first run -> setup admin
        self.assertIn("/setup", admin.get("/").headers["Location"])
        self.post(admin, "/setup", name="Admin", email="a@x.com",
                  password="password1", confirm="password1")
        # register + login
        r = self.post(owner, "/register", name="Own", email="o@x.com",
                      password="password1", confirm="password1")
        self.assertIn("Welcome, Own", r.get_data(as_text=True))
        self.post(finder, "/register", name="Fin", email="f@x.com",
                  password="password1", confirm="password1")
        # wrong login
        bad = self.post(self.client(), "/login", email="o@x.com", password="nope")
        self.assertIn("Incorrect email or password", bad.get_data(as_text=True))
        # report lost with photo
        img = io.BytesIO(); Image.new("RGB", (20, 20), "red").save(img, "PNG"); img.seek(0)
        c = owner
        r = c.post("/report/lost", data={
            "csrf": self.token(c, "/report/lost"), "name": "Black wallet",
            "category": "Others", "description": "black leather wallet",
            "location": "Library", "event_date": "2026-01-01",
            "photo": (img, "w.png")}, follow_redirects=True)
        page = r.get_data(as_text=True)
        self.assertIn("Black wallet", page)
        self.assertIn("/photo/", page)
        # report found by another user -> match
        r = self.post(finder, "/report/found", name="Black wallet",
                      category="Others", description="leather wallet black",
                      location="Library", event_date="2026-01-02")
        self.assertIn("1 possible match", r.get_data(as_text=True))
        self.assertIn("Black wallet", finder.get("/matches").get_data(as_text=True))
        # search
        self.assertIn("Black wallet", finder.get("/search?keyword=wallet").get_data(as_text=True))
        # contact
        r = self.post(finder, "/item/1/contact")
        self.assertIn("Verify ownership", r.get_data(as_text=True))
        # finder cannot resolve someone else's report
        r = self.post(finder, "/item/1/status", status="Resolved")
        self.assertIn("your own reports only", r.get_data(as_text=True))
        # owner resolves
        r = self.post(owner, "/item/1/status", status="Resolved")
        self.assertIn("Resolved", r.get_data(as_text=True))
        # admin hide; others can't see
        self.post(admin, "/item/2/hide", hidden="1")
        self.assertEqual(owner.get("/item/2").status_code, 404)
        self.assertEqual(owner.get("/admin").status_code, 403)

    def test_csrf_required(self):
        c = self.client()
        self.assertEqual(c.post("/login", data={"email": "a", "password": "b"}).status_code, 400)

    def test_login_required(self):
        self.assertEqual(self.client().get("/search").status_code, 302)


if __name__ == "__main__":
    unittest.main()
