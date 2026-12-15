import os
import sqlite3
import secrets
from functools import wraps
from datetime import datetime
from flask import Flask, render_template, request, redirect, url_for, session, flash, g, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(BASE_DIR, "fixmycampus.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp"}

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-key")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB per upload

CATEGORIES = ["Electrical", "Plumbing", "Internet", "Furniture", "Laboratory", "Cleanliness", "Other"]
STATUSES = ["Pending", "Assigned", "In Progress", "Resolved"]
LOCATIONS = ["Academic Block", "Library", "Computer Lab", "Science Lab", "Canteen", "Hostel", "Auditorium", "Sports Area", "Other"]


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'student',
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS complaints (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            photo TEXT,
            status TEXT NOT NULL DEFAULT 'Pending',
            assigned_to TEXT,
            admin_note TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        );
    """)
    # Create a demo admin only when no admin account exists.
    admin = db.execute("SELECT id FROM users WHERE role='admin' LIMIT 1").fetchone()
    if not admin:
        db.execute(
            "INSERT INTO users (name,email,password_hash,role,created_at) VALUES (?,?,?,?,?)",
            ("Administrator", "admin@fixmycampus.local",
             generate_password_hash("Admin@123"), "admin", datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
    db.commit()
    db.close()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if session.get("role") != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def csrf_token():
    if "_csrf_token" not in session:
        session["_csrf_token"] = secrets.token_hex(16)
    return session["_csrf_token"]


app.jinja_env.globals["csrf_token"] = csrf_token


@app.before_request
def protect_post_requests():
    if request.method == "POST":
        token = request.form.get("_csrf_token", "")
        if not token or token != session.get("_csrf_token"):
            abort(400, description="The form expired or could not be verified. Please go back and try again.")


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def index():
    db = get_db()
    counts = {
        "total": db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0],
        "resolved": db.execute("SELECT COUNT(*) FROM complaints WHERE status='Resolved'").fetchone()[0],
        "open": db.execute("SELECT COUNT(*) FROM complaints WHERE status!='Resolved'").fetchone()[0],
    }
    recent = db.execute("""
        SELECT c.*, u.name AS reporter FROM complaints c
        JOIN users u ON u.id=c.user_id
        ORDER BY c.created_at DESC LIMIT 5
    """).fetchall()
    return render_template("home.html", counts=counts, recent=recent)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not name or not email or len(password) < 8:
            flash("Enter your name, a valid email and a password with at least 8 characters.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        else:
            try:
                get_db().execute(
                    "INSERT INTO users (name,email,password_hash,role,created_at) VALUES (?,?,?,?,?)",
                    (name, email, generate_password_hash(password), "student", datetime.now().strftime("%Y-%m-%d %H:%M"))
                )
                get_db().commit()
                flash("Account created. You can now log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("An account with that email already exists.", "danger")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]
            session["_csrf_token"] = secrets.token_hex(16)
            return redirect(url_for("dashboard"))
        flash("Incorrect email or password.", "danger")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@login_required
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    db = get_db()
    if session["role"] == "admin":
        complaints = db.execute("""
            SELECT c.*, u.name AS reporter FROM complaints c
            JOIN users u ON u.id=c.user_id ORDER BY c.created_at DESC
        """).fetchall()
        counts = {
            "total": db.execute("SELECT COUNT(*) FROM complaints").fetchone()[0],
            "pending": db.execute("SELECT COUNT(*) FROM complaints WHERE status='Pending'").fetchone()[0],
            "assigned": db.execute("SELECT COUNT(*) FROM complaints WHERE status='Assigned'").fetchone()[0],
            "progress": db.execute("SELECT COUNT(*) FROM complaints WHERE status='In Progress'").fetchone()[0],
            "resolved": db.execute("SELECT COUNT(*) FROM complaints WHERE status='Resolved'").fetchone()[0],
        }
    else:
        complaints = db.execute("""
            SELECT c.*, u.name AS reporter FROM complaints c
            JOIN users u ON u.id=c.user_id WHERE c.user_id=?
            ORDER BY c.created_at DESC
        """, (session["user_id"],)).fetchall()
        counts = {
            "total": db.execute("SELECT COUNT(*) FROM complaints WHERE user_id=?", (session["user_id"],)).fetchone()[0],
            "pending": db.execute("SELECT COUNT(*) FROM complaints WHERE user_id=? AND status='Pending'", (session["user_id"],)).fetchone()[0],
            "resolved": db.execute("SELECT COUNT(*) FROM complaints WHERE user_id=? AND status='Resolved'", (session["user_id"],)).fetchone()[0],
        }
    return render_template("dashboard.html", complaints=complaints, counts=counts)


@app.route("/complaints")
@login_required
def complaints():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    sql = """SELECT c.*, u.name AS reporter FROM complaints c
             JOIN users u ON u.id=c.user_id WHERE 1=1"""
    params = []
    if q:
        sql += " AND (c.title LIKE ? OR c.description LIKE ? OR c.location LIKE ?)"
        params.extend([f"%{q}%"] * 3)
    if category in CATEGORIES:
        sql += " AND c.category=?"
        params.append(category)
    sql += " ORDER BY c.created_at DESC"
    rows = get_db().execute(sql, params).fetchall()
    return render_template("complaints.html", complaints=rows, q=q, category=category, categories=CATEGORIES)


@app.route("/complaint/new", methods=["GET", "POST"])
@login_required
def new_complaint():
    if session["role"] != "student":
        abort(403)
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "")
        location = request.form.get("location", "")
        photo = request.files.get("photo")
        if not title or not description or category not in CATEGORIES or location not in LOCATIONS:
            flash("Please complete all required fields with valid selections.", "danger")
        elif len(title) > 100 or len(description) > 1000:
            flash("Title must be 100 characters or fewer and description 1,000 characters or fewer.", "danger")
        else:
            filename = None
            if photo and photo.filename:
                if not allowed_file(photo.filename):
                    flash("Photo must be PNG, JPG, JPEG, GIF or WEBP.", "danger")
                    return render_template("new_complaint.html", categories=CATEGORIES, locations=LOCATIONS)
                safe_name = secure_filename(photo.filename)
                filename = f"{secrets.token_hex(8)}_{safe_name}"
                photo.save(os.path.join(UPLOAD_FOLDER, filename))
            now = datetime.now().strftime("%Y-%m-%d %H:%M")
            get_db().execute("""
                INSERT INTO complaints
                (user_id,title,description,category,location,photo,status,created_at,updated_at)
                VALUES (?,?,?,?,?,?, 'Pending', ?, ?)
            """, (session["user_id"], title, description, category, location, filename, now, now))
            get_db().commit()
            flash("Your complaint has been submitted successfully.", "success")
            return redirect(url_for("dashboard"))
    return render_template("new_complaint.html", categories=CATEGORIES, locations=LOCATIONS)


@app.route("/complaint/<int:complaint_id>")
@login_required
def complaint_detail(complaint_id):
    complaint = get_db().execute("""
        SELECT c.*, u.name AS reporter, u.email AS reporter_email
        FROM complaints c JOIN users u ON u.id=c.user_id WHERE c.id=?
    """, (complaint_id,)).fetchone()
    if not complaint:
        abort(404)
    if session["role"] != "admin" and complaint["user_id"] != session["user_id"]:
        abort(403)
    return render_template("complaint_detail.html", complaint=complaint, statuses=STATUSES)


@app.route("/admin/complaint/<int:complaint_id>/update", methods=["POST"])
@admin_required
def update_complaint(complaint_id):
    status = request.form.get("status", "")
    assigned_to = request.form.get("assigned_to", "").strip()
    admin_note = request.form.get("admin_note", "").strip()
    if status not in STATUSES:
        abort(400)
    now = datetime.now().strftime("%Y-%m-%d %H:%M")
    cur = get_db().execute("""
        UPDATE complaints SET status=?, assigned_to=?, admin_note=?, updated_at=?
        WHERE id=?
    """, (status, assigned_to or None, admin_note or None, now, complaint_id))
    get_db().commit()
    if cur.rowcount == 0:
        abort(404)
    flash("Complaint details updated.", "success")
    return redirect(url_for("complaint_detail", complaint_id=complaint_id))


@app.route("/admin/complaint/<int:complaint_id>/delete", methods=["POST"])
@admin_required
def delete_complaint(complaint_id):
    row = get_db().execute("SELECT photo FROM complaints WHERE id=?", (complaint_id,)).fetchone()
    if not row:
        abort(404)
    get_db().execute("DELETE FROM complaints WHERE id=?", (complaint_id,))
    get_db().commit()
    if row["photo"]:
        path = os.path.join(UPLOAD_FOLDER, row["photo"])
        if os.path.isfile(path):
            os.remove(path)
    flash("Complaint deleted.", "success")
    return redirect(url_for("dashboard"))


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="The page or complaint could not be found."), 404


@app.errorhandler(400)
def bad_request(error):
    return render_template("error.html", code=400, message=getattr(error, "description", "Invalid request.")), 400


@app.errorhandler(413)
def too_large(_error):
    return render_template("error.html", code=413, message="The uploaded file is too large. Maximum size is 5 MB."), 413


if __name__ == "__main__":
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    init_db()
    app.run(debug=True)
