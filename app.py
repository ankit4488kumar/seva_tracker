"""
Seva Tracker - log Seva sessions (Seva at Home / SH - Satsang Hall) with hours.

Stack: Python + Flask (web) + SQLite (open-source SQL database) + CSV export.
Run:   python app.py   then open http://127.0.0.1:5000
"""
import csv
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta
from functools import wraps

from flask import (Flask, Response, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
DB_PATH = os.path.join(DATA_DIR, "seva.db")
CSV_PATH = os.path.join(DATA_DIR, "seva_records.csv")
SCHEMA_PATH = os.path.join(BASE_DIR, "schema.sql")
SECRET_PATH = os.path.join(DATA_DIR, ".secret_key")
SATSANGIS_CSV = os.path.join(DATA_DIR, "satsangis.csv")   # user list: hazri_id,username,password,is_admin

SEVA_TYPES = ["Seva at Home", "SH (Satsang Hall)"]
CSV_COLUMNS = ["record_id", "user_id", "username", "seva_type", "seva_details",
               "start_time", "end_time", "hours_of_seva"]
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
TIME_FMT = "%Y-%m-%d %H:%M:%S"

os.makedirs(DATA_DIR, exist_ok=True)


def load_secret_key():
    """Keep one random secret per install so logins survive restarts."""
    if os.path.exists(SECRET_PATH):
        with open(SECRET_PATH) as f:
            return f.read().strip()
    key = secrets.token_hex(32)
    with open(SECRET_PATH, "w") as f:
        f.write(key)
    return key


app = Flask(__name__)
app.secret_key = os.environ.get("SEVA_SECRET_KEY") or load_secret_key()


# ---------------------------------------------------------------- database
def get_db():
    if "db" not in g:
        # timeout: if two satsangis save at the same instant, wait instead of failing
        g.db = sqlite3.connect(DB_PATH, timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    with sqlite3.connect(DB_PATH) as conn, open(SCHEMA_PATH) as f:
        conn.execute("PRAGMA journal_mode=WAL")   # many readers + one writer at a time, no "database is locked"
        conn.executescript(f.read())
        # Upgrade databases created before these columns existed.
        cols = {r[1] for r in conn.execute("PRAGMA table_info(users)")}
        if "login_token" not in cols:
            conn.execute("ALTER TABLE users ADD COLUMN login_token TEXT")


# ---------------------------------------------------------------- helpers
def valid_password_format(value):
    """Password must be a real date written as YYYY-MM-DD."""
    if not DATE_RE.match(value or ""):
        return False
    try:
        datetime.strptime(value, "%Y-%m-%d")
        return True
    except ValueError:
        return False


def now_str():
    return datetime.now().strftime(TIME_FMT)


def hours_between(start, end):
    delta = datetime.strptime(end, TIME_FMT) - datetime.strptime(start, TIME_FMT)
    return round(delta.total_seconds() / 3600, 2)


def fmt_hours(hours):
    """2.5 -> '2h 30m'"""
    if hours is None:
        return "-"
    total_min = int(round(hours * 60))
    h, m = divmod(total_min, 60)
    return f"{h}h {m:02d}m"


app.jinja_env.filters["hm"] = fmt_hours


def write_csv():
    """Rewrite data/seva_records.csv with every completed session (all users)."""
    rows = get_db().execute(
        """SELECT s.record_id, s.user_id, u.username, s.seva_type,
                  COALESCE(s.seva_details, '') AS seva_details,
                  s.start_time, s.end_time, s.hours_of_seva
           FROM seva_sessions s JOIN users u ON u.user_id = s.user_id
           WHERE s.end_time IS NOT NULL
           ORDER BY s.record_id"""
    ).fetchall()
    tmp = f"{CSV_PATH}.{os.getpid()}.{secrets.token_hex(4)}.tmp"   # unique, so simultaneous stops don't clash
    with open(tmp, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(CSV_COLUMNS)
        for r in rows:
            w.writerow([r[c] for c in CSV_COLUMNS])
    os.replace(tmp, CSV_PATH)


def login_required(view):
    """One login per satsangi at a time: each sign-in issues a new token, and any
    other browser still holding the old token is signed out on its next click."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            return redirect(url_for("login"))
        row = get_db().execute(
            "SELECT login_token FROM users WHERE user_id = ?", (session["user_id"],)
        ).fetchone()
        if not row:   # old cookie for a user that no longer exists (e.g. database was reset)
            session.clear()
            flash("Please sign in again.", "error")
            return redirect(url_for("login"))
        if not session.get("token"):   # cookie from before single-login was added
            session.clear()
            flash("Please sign in again.", "error")
            return redirect(url_for("login"))
        if not row["login_token"] or not secrets.compare_digest(row["login_token"], session["token"]):
            session.clear()
            flash("You were signed out because this account was signed in somewhere else.", "error")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped


def current_is_admin():
    """Admin rights come only from satsangis.csv and are re-read on every request,
    so changing is_admin to No takes effect immediately."""
    user = load_satsangis().get(session.get("username", "").lower())
    return bool(user and user["user_id"] == session.get("user_id") and user["is_admin"])


def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not current_is_admin():
            session["is_admin"] = False
            flash("That page is for admins only.", "error")
            return redirect(url_for("dashboard"))
        return view(*args, **kwargs)
    return wrapped


def active_session(user_id):
    return get_db().execute(
        "SELECT * FROM seva_sessions WHERE user_id = ? AND end_time IS NULL",
        (user_id,),
    ).fetchone()


# ---------------------------------------------------------------- satsangis (users)
def load_satsangis():
    """Read data/satsangis.csv fresh on every login, so edits apply without a restart.

    Columns: hazri_id,username,password,is_admin   (password = YYYY-MM-DD, is_admin = Yes/No)
    Rows with a missing hazri_id, username, or a badly formatted password are skipped.
    A blank or missing is_admin means No; anything other than Yes/No is treated as No.
    """
    users = {}
    if not os.path.exists(SATSANGIS_CSV):
        app.logger.error("Users file not found: %s", SATSANGIS_CSV)
        return users
    with open(SATSANGIS_CSV, newline="", encoding="utf-8-sig") as f:   # utf-8-sig handles Excel's BOM
        reader = csv.DictReader(f)
        reader.fieldnames = [h.strip().lower() for h in (reader.fieldnames or [])]
        for line_no, row in enumerate(reader, start=2):
            # hazri_id is the satsangi's ID; older files used user_id, still accepted.
            uid = (row.get("hazri_id") or row.get("user_id") or "").strip()
            name = (row.get("username") or "").strip()
            pwd = (row.get("password") or "").strip()
            if not uid.isdigit() or not name or not valid_password_format(pwd):
                app.logger.warning("satsangis.csv line %d skipped (check hazri_id/username/password)", line_no)
                continue
            flag = (row.get("is_admin") or "no").strip().lower()
            if flag not in ("yes", "no"):
                app.logger.warning("satsangis.csv line %d: is_admin must be Yes or No (got %r), using No", line_no, flag)
            users[name.lower()] = {"user_id": int(uid), "username": name, "password": pwd,
                                   "is_admin": flag == "yes"}
    return users


def sync_user(user):
    """Mirror the CSV user into the database so seva records link to a user_id.

    If an older row (e.g. from the earlier sign-up page) already uses this username
    with a different user_id, rename that old row so its seva history is kept.
    """
    db = get_db()
    db.execute(
        "UPDATE users SET username = username || '_old' || user_id "
        "WHERE username = ? AND user_id <> ?",
        (user["username"], user["user_id"]),
    )
    db.execute(
        """INSERT INTO users (user_id, username, password_hash, created_at)
           VALUES (?, ?, ?, ?)
           ON CONFLICT(user_id) DO UPDATE SET username = excluded.username,
                                              password_hash = excluded.password_hash""",
        (user["user_id"], user["username"], generate_password_hash(user["password"], method="pbkdf2:sha256"), now_str()),
    )
    db.commit()


# ---------------------------------------------------------------- auth
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()
        if not valid_password_format(password):
            flash("Password must be a date in YYYY-MM-DD format, for example 1990-04-15.", "error")
        else:
            user = load_satsangis().get(username.lower())
            if user and secrets.compare_digest(user["password"], password):
                sync_user(user)
                token = secrets.token_hex(16)
                db = get_db()
                if session.get("user_id") and session["user_id"] != user["user_id"]:
                    # Switching user on a shared device: end the previous person's login.
                    db.execute("UPDATE users SET login_token = NULL WHERE user_id = ? AND login_token = ?",
                               (session["user_id"], session.get("token", "")))
                db.execute("UPDATE users SET login_token = ? WHERE user_id = ?", (token, user["user_id"]))
                db.commit()
                session.clear()
                session["user_id"] = user["user_id"]
                session["username"] = user["username"]
                session["token"] = token
                session["is_admin"] = user["is_admin"]
                return redirect(url_for("admin") if user["is_admin"] else url_for("dashboard"))
            flash("Username or password is incorrect.", "error")
    # Someone already signed in on this browser? Offer to continue or switch user.
    signed_in = None
    if "user_id" in session:
        row = get_db().execute("SELECT login_token FROM users WHERE user_id = ?",
                               (session["user_id"],)).fetchone()
        if row and row["login_token"] and secrets.compare_digest(row["login_token"], session.get("token", "")):
            signed_in = session["username"]
        else:
            session.clear()
    return render_template("login.html", signed_in=signed_in)


@app.route("/logout")
def logout():
    if "user_id" in session:
        get_db().execute("UPDATE users SET login_token = NULL WHERE user_id = ? AND login_token = ?",
                         (session["user_id"], session.get("token", "")))
        get_db().commit()
    session.clear()
    flash("You have signed out.", "ok")
    return redirect(url_for("login"))


# ---------------------------------------------------------------- seva
@app.route("/dashboard")
@login_required
def dashboard():
    uid = session["user_id"]
    db = get_db()
    history = db.execute(
        """SELECT * FROM seva_sessions
           WHERE user_id = ? AND end_time IS NOT NULL
           ORDER BY record_id DESC LIMIT 50""",
        (uid,),
    ).fetchall()
    totals = db.execute(
        "SELECT * FROM v_seva_hours_by_user WHERE user_id = ?", (uid,)
    ).fetchone()
    session["is_admin"] = current_is_admin()
    return render_template(
        "dashboard.html",
        active=active_session(uid),
        history=history,
        totals=totals,
        seva_types=SEVA_TYPES,
    )


@app.route("/start", methods=["POST"])
@login_required
def start_seva():
    uid = session["user_id"]
    seva_type = request.form.get("seva_type")
    details = request.form.get("seva_details", "").strip()[:500] or None
    if seva_type not in SEVA_TYPES:
        flash("Choose where you're doing seva: Seva at Home or SH (Satsang Hall).", "error")
    elif active_session(uid):
        flash("A seva is already in progress. Stop it before starting a new one.", "error")
    else:
        get_db().execute(
            """INSERT INTO seva_sessions (user_id, seva_type, seva_details, start_time)
               VALUES (?, ?, ?, ?)""",
            (uid, seva_type, details, now_str()),
        )
        get_db().commit()
        flash("Seva started.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/stop", methods=["POST"])
@login_required
def stop_seva():
    uid = session["user_id"]
    current = active_session(uid)
    if not current:
        flash("No seva is in progress.", "error")
        return redirect(url_for("dashboard"))
    end = now_str()
    hours = hours_between(current["start_time"], end)
    get_db().execute(
        "UPDATE seva_sessions SET end_time = ?, hours_of_seva = ? WHERE record_id = ?",
        (end, hours, current["record_id"]),
    )
    get_db().commit()
    write_csv()
    flash(f"Seva stopped. You served {fmt_hours(hours)}.", "ok")
    return redirect(url_for("dashboard"))


@app.route("/export")
@login_required
def export_csv():
    """Download the signed-in user's own records as CSV."""
    rows = get_db().execute(
        """SELECT s.record_id, s.user_id, u.username, s.seva_type,
                  COALESCE(s.seva_details, '') AS seva_details,
                  s.start_time, s.end_time, s.hours_of_seva
           FROM seva_sessions s JOIN users u ON u.user_id = s.user_id
           WHERE s.user_id = ? AND s.end_time IS NOT NULL
           ORDER BY s.record_id""",
        (session["user_id"],),
    ).fetchall()

    def generate():
        yield ",".join(CSV_COLUMNS) + "\n"
        for r in rows:
            vals = []
            for c in CSV_COLUMNS:
                v = "" if r[c] is None else str(r[c])
                if any(ch in v for ch in ',"\n'):
                    v = '"' + v.replace('"', '""') + '"'
                vals.append(v)
            yield ",".join(vals) + "\n"

    filename = f"seva_{session['username']}_{datetime.now():%Y%m%d}.csv"
    return Response(generate(), mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


# ---------------------------------------------------------------- admin
RANGES = {"7": 7, "30": 30, "90": 90, "365": 365, "all": None}
RANGE_LABELS = {"7": "Last 7 days", "30": "Last 30 days", "90": "Last 90 days",
                "365": "Last 12 months", "all": "All time"}


@app.route("/admin")
@admin_required
def admin():
    """Dashboard of every satsangi's seva, for users with is_admin = Yes."""
    rng = request.args.get("range", "30")
    if rng not in RANGES:
        rng = "30"
    days = RANGES[rng]
    db = get_db()
    today = datetime.now().date()
    since = (today - timedelta(days=days - 1)).isoformat() if days else "0000-00-00"

    done = db.execute(
        """SELECT s.user_id, s.seva_type, s.start_time, s.hours_of_seva
           FROM seva_sessions s
           WHERE s.end_time IS NOT NULL AND substr(s.start_time, 1, 10) >= ?""",
        (since,),
    ).fetchall()

    # Every satsangi in the CSV, including those with no seva yet.
    people = {}
    for u in load_satsangis().values():
        people[u["user_id"]] = {"user_id": u["user_id"], "username": u["username"],
                                "is_admin": u["is_admin"], "sessions": 0,
                                "home": 0.0, "sh": 0.0, "last": None, "active": None}
    for r in db.execute("SELECT user_id, username FROM users"):
        people.setdefault(r["user_id"], {"user_id": r["user_id"], "username": r["username"],
                                         "is_admin": False, "sessions": 0, "home": 0.0,
                                         "sh": 0.0, "last": None, "active": None})

    by_day = {}
    for r in done:
        p = people.get(r["user_id"])
        if p is None:
            continue
        key = "home" if r["seva_type"] == "Seva at Home" else "sh"
        p[key] += r["hours_of_seva"] or 0
        p["sessions"] += 1
        day = r["start_time"][:10]
        p["last"] = max(p["last"] or "", day)
        d = by_day.setdefault(day, {"home": 0.0, "sh": 0.0})
        d[key] += r["hours_of_seva"] or 0

    for r in db.execute("SELECT user_id, seva_type, start_time FROM seva_sessions WHERE end_time IS NULL"):
        if r["user_id"] in people:
            people[r["user_id"]]["active"] = {"seva_type": r["seva_type"], "start_time": r["start_time"]}

    # Continuous run of days for the time chart (missing days = 0).
    if days:
        first = today - timedelta(days=days - 1)
    else:
        first = min((datetime.strptime(d, "%Y-%m-%d").date() for d in by_day), default=today)
    timeline = []
    day = first
    while day <= today:
        k = day.isoformat()
        v = by_day.get(k, {"home": 0.0, "sh": 0.0})
        timeline.append({"date": k, "home": round(v["home"], 2), "sh": round(v["sh"], 2)})
        day += timedelta(days=1)

    rows = sorted(people.values(), key=lambda p: (-(p["home"] + p["sh"]), p["username"].lower()))
    for p in rows:
        p["home"] = round(p["home"], 2)
        p["sh"] = round(p["sh"], 2)
        p["total"] = round(p["home"] + p["sh"], 2)

    home_total = round(sum(p["home"] for p in rows), 2)
    sh_total = round(sum(p["sh"] for p in rows), 2)
    stats = {
        "total": round(home_total + sh_total, 2),
        "home": home_total,
        "sh": sh_total,
        "sessions": sum(p["sessions"] for p in rows),
        "serving": sum(1 for p in rows if p["sessions"]),
        "people": len(rows),
        "active": sum(1 for p in rows if p["active"]),
    }

    recent = db.execute(
        """SELECT s.*, u.username FROM seva_sessions s JOIN users u ON u.user_id = s.user_id
           WHERE s.end_time IS NOT NULL AND substr(s.start_time, 1, 10) >= ?
           ORDER BY s.start_time DESC LIMIT 25""",
        (since,),
    ).fetchall()

    chart_data = {
        "timeline": timeline,
        "people": [{"name": p["username"], "home": p["home"], "sh": p["sh"]} for p in rows if p["total"] > 0],
    }
    # Table lists only satsangis with seva in this range (or a session running now).
    table_rows = [p for p in rows if p["sessions"] or p["active"]]
    return render_template(
        "admin.html", rows=table_rows, stats=stats, recent=recent, rng=rng,
        range_labels=RANGE_LABELS, chart_data=chart_data,
    )


@app.route("/admin/export")
@admin_required
def admin_export():
    """Download every satsangi's completed seva records."""
    write_csv()
    with open(CSV_PATH, encoding="utf-8") as f:
        body = f.read()
    filename = f"seva_all_satsangis_{datetime.now():%Y%m%d}.csv"
    return Response(body, mimetype="text/csv",
                    headers={"Content-Disposition": f"attachment; filename={filename}"})


@app.errorhandler(500)
def server_error(err):
    app.logger.exception("Internal error: %s", err)
    return ("Something went wrong. Check the Terminal window for the error details, "
            "then go back to the Seva Tracker home page."), 500


init_db()

def lan_ip():
    """This computer's address on the local Wi-Fi/network (what phones should open)."""
    import socket
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))   # no packet is sent; just picks the outgoing interface
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


if __name__ == "__main__":
    # 0.0.0.0 = accept connections from other devices on the same network.
    # Set SEVA_HOST=127.0.0.1 to allow this computer only.
    host = os.environ.get("SEVA_HOST", "0.0.0.0")
    port = int(os.environ.get("SEVA_PORT", "5000"))
    print(f"Database : {DB_PATH}")
    print(f"CSV file : {CSV_PATH}")
    print(f"Users    : {SATSANGIS_CSV}")
    print(f"\nOn this computer : http://127.0.0.1:{port}")
    if host == "0.0.0.0":
        print(f"On phones/laptops on the same Wi-Fi : http://{lan_ip()}:{port}\n")
    try:
        from waitress import serve   # multi-user production server
        serve(app, host=host, port=port, threads=16)
    except ImportError:
        print("(waitress not installed - using Flask's built-in server; run: pip install waitress)")
        app.run(host=host, port=port, debug=False, threaded=True)
