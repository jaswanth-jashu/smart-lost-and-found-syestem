"""Flask web application. All rules live in the lostfound package."""

import secrets
import tempfile
from functools import wraps
from pathlib import Path

from flask import (Flask, abort, flash, g, redirect, render_template, request,
                   send_from_directory, session, url_for)

from lostfound import auth, config, items, matching
from lostfound.database import Database
from lostfound.errors import AppError


def create_app(data_dir=config.DATA_DIR):
    data_dir = Path(data_dir)
    data_dir.mkdir(parents=True, exist_ok=True)
    photo_dir = data_dir / config.PHOTO_FOLDER

    key_file = data_dir / "secret_key"
    if not key_file.exists():
        key_file.write_text(secrets.token_hex(32))

    app = Flask(__name__)
    app.config.update(
        SECRET_KEY=key_file.read_text(),
        MAX_CONTENT_LENGTH=config.MAX_PHOTO_BYTES + 512 * 1024,
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
    )

    # ---- database per request (SQLite connections are not shared between threads)
    def db():
        if "db" not in g:
            g.db = Database(data_dir / config.DATABASE_NAME)
        return g.db

    @app.teardown_appcontext
    def close_db(_):
        conn = g.pop("db", None)
        if conn:
            conn.close()

    # ---- session / CSRF helpers
    def current_user():
        if "user" not in session:
            return None
        return auth.User(**session["user"])

    def login_required(view):
        @wraps(view)
        def wrapper(*a, **kw):
            user = current_user()
            if user is None:
                if not auth.has_admin(db()):
                    return redirect(url_for("setup"))
                return redirect(url_for("login"))
            return view(user, *a, **kw)
        return wrapper

    def admin_required(view):
        @login_required
        @wraps(view)
        def wrapper(user, *a, **kw):
            if not user.is_admin:
                abort(403)
            return view(user, *a, **kw)
        return wrapper

    @app.before_request
    def csrf_protect():
        if request.method == "POST":
            token = session.get("csrf")
            if not token or token != request.form.get("csrf"):
                abort(400, "Invalid or missing form token. Go back and try again.")

    @app.context_processor
    def inject():
        session.setdefault("csrf", secrets.token_hex(16))
        return {"csrf": session["csrf"], "user": current_user(),
                "title_app": config.APP_TITLE, "config": config}

    def sign_in(user):
        session.clear()
        session["user"] = {"id": user.id, "name": user.name,
                           "email": user.email, "is_admin": user.is_admin}

    def fail(error):
        flash(str(error), "error")

    # ---- account pages (Step 2)
    @app.route("/setup", methods=["GET", "POST"])
    def setup():
        if auth.has_admin(db()):
            return redirect(url_for("login"))
        if request.method == "POST":
            f = request.form
            try:
                if f["password"] != f["confirm"]:
                    raise AppError("The two passwords do not match.")
                sign_in(auth.create_first_admin(db(), f["name"], f["email"], f["password"]))
                return redirect(url_for("dashboard"))
            except AppError as e:
                fail(e)
        return render_template("account.html", mode="setup")

    @app.route("/register", methods=["GET", "POST"])
    def register():
        if request.method == "POST":
            f = request.form
            try:
                if f["password"] != f["confirm"]:
                    raise AppError("The two passwords do not match.")
                sign_in(auth.register(db(), f["name"], f["email"], f["password"]))
                flash("Account created. Welcome!", "ok")
                return redirect(url_for("dashboard"))
            except AppError as e:
                fail(e)
        return render_template("account.html", mode="register")

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if not auth.has_admin(db()):
            return redirect(url_for("setup"))
        if request.method == "POST":
            try:
                sign_in(auth.login(db(), request.form["email"], request.form["password"]))
                return redirect(url_for("dashboard"))
            except AppError as e:
                fail(e)
        return render_template("account.html", mode="login")

    @app.post("/logout")
    def logout():
        session.clear()
        return redirect(url_for("login"))

    # ---- dashboard (Step 3)
    @app.route("/")
    @login_required
    def dashboard(user):
        return render_template("dashboard.html", stats=items.statistics(db(), user),
                               recent=items.search(db(), user)[:5])

    # ---- report lost / found (Steps 4-5)
    @app.route("/report/<kind>", methods=["GET", "POST"])
    @login_required
    def report(user, kind):
        kind = kind.capitalize()
        if kind not in config.KINDS:
            abort(404)
        if request.method == "POST":
            f = request.form
            tmp = None
            try:
                upload = request.files.get("photo")
                if upload and upload.filename:
                    handle = tempfile.NamedTemporaryFile(delete=False)
                    upload.save(handle)
                    handle.close()
                    tmp = handle.name
                item_id, count = items.add_report(
                    db(), user, kind, f["name"], f["category"], f["description"],
                    f["location"], f["event_date"], tmp, photo_dir)
                flash(f"{kind} report saved. "
                      f"{count} possible match(es) found." if count else
                      f"{kind} report saved. No possible matches yet.", "ok")
                return redirect(url_for("item", item_id=item_id))
            except AppError as e:
                fail(e)
            finally:
                if tmp:
                    Path(tmp).unlink(missing_ok=True)
        from datetime import date
        return render_template("report.html", kind=kind, today=date.today().isoformat())

    # ---- search (Step 6)
    @app.route("/search")
    @login_required
    def search(user):
        a = request.args
        results, searched = [], any(v for v in a.values())
        try:
            results = items.search(
                db(), user, a.get("keyword", ""), a.get("kind") or None,
                a.get("category") or None, a.get("location", ""),
                a.get("date_from", ""), a.get("date_to", ""), a.get("status") or None)
        except AppError as e:
            fail(e)
        return render_template("search.html", results=results, a=a, searched=searched)

    @app.route("/my")
    @login_required
    def my(user):
        return render_template("list.html", heading="My reports",
                               results=items.my_reports(db(), user))

    # ---- matches (Step 7)
    @app.route("/matches")
    @login_required
    def matches(user):
        return render_template("matches.html", rows=matching.list_matches(db(), user))

    # ---- item detail, contact, status (Steps 8-9)
    @app.route("/item/<int:item_id>")
    @login_required
    def item(user, item_id):
        try:
            row = items.get_item(db(), user, item_id)
        except AppError:
            abort(404)
        owner = row["user_id"] == user.id
        requests_ = []
        if owner or user.is_admin:
            requests_ = items.contact_requests(db(), user, item_id)
        opposite = "found_id" if row["kind"] == "Lost" else "lost_id"
        mine = "lost_id" if row["kind"] == "Lost" else "found_id"
        related = db().query(
            f"SELECT i.id, i.name, i.location, i.event_date, m.score FROM matches m "
            f"JOIN items i ON i.id = m.{opposite} WHERE m.{mine} = ? "
            f"AND i.status = 'Open' AND i.is_hidden = 0 ORDER BY m.score DESC",
            (item_id,))
        return render_template("item.html", it=row, owner=owner,
                               requests=requests_, related=related)

    @app.post("/item/<int:item_id>/contact")
    @login_required
    def contact(user, item_id):
        try:
            name, email = items.request_contact(db(), user, item_id)
            flash(f"Contact request recorded. Reporter: {name} ({email}). "
                  "Verify ownership before arranging a return.", "ok")
        except AppError as e:
            fail(e)
        return redirect(url_for("item", item_id=item_id))

    @app.post("/item/<int:item_id>/status")
    @login_required
    def status(user, item_id):
        try:
            items.set_status(db(), user, item_id, request.form.get("status", ""))
            flash("Status updated.", "ok")
        except AppError as e:
            fail(e)
        return redirect(url_for("item", item_id=item_id))

    @app.post("/item/<int:item_id>/hide")
    @admin_required
    def hide(user, item_id):
        try:
            items.set_hidden(db(), user, item_id, request.form.get("hidden") == "1")
            flash("Visibility updated.", "ok")
        except AppError as e:
            fail(e)
        return redirect(request.form.get("next") or url_for("item", item_id=item_id))

    @app.route("/admin")
    @admin_required
    def admin(user):
        users = db().query("SELECT id, name, email, is_admin, created_at FROM users ORDER BY id")
        return render_template("admin.html", results=items.search(db(), user), users=users)

    @app.route("/photo/<name>")
    @login_required
    def photo(user, name):
        if not name.endswith(".jpg") or "/" in name or "\\" in name:
            abort(404)
        return send_from_directory(photo_dir, name)

    @app.errorhandler(403)
    @app.errorhandler(404)
    @app.errorhandler(400)
    @app.errorhandler(413)
    def error_page(e):
        msg = getattr(e, "description", "Error")
        if e.code == 413:
            msg = "The uploaded file is too large (5 MB maximum)."
        return render_template("error.html", code=e.code, message=msg), e.code

    return app
