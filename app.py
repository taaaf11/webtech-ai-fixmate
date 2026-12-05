import json
import os
import secrets
import sqlite3

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import generate_password_hash, check_password_hash

import ai_rules_newer as ai_kb
import jev

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.path.join(BASE_DIR, "fixmate.db")

# On serverless hosts (like Vercel) the project folder is READ-ONLY, so the
# database file cannot be created next to the code. There we keep it in the
# writable /tmp folder instead. Locally nothing changes.
if not os.access(BASE_DIR, os.W_OK):
    DB_FILE = "/tmp/fixmate.db"

# The "frontend" folder holds plain HTML files. Flask serves them as static
# files, so the browser opens http://127.0.0.1:5000/index.html directly.
# There are no Jinja templates: the pages are pure HTML and talk to the
# API below with fetch().
app = Flask(__name__, static_folder="frontend", static_url_path="")

# A secret key lets Flask sign the session cookie, so a visitor cannot
# forge a "logged in" session by editing the cookie in the browser.
# The key is NOT written in the code: set it with an environment variable
# when you deploy, and if none is set a fresh random key is made each
# start (everyone simply has to log in again after a restart — fine for
# development).
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)


# ------------------------------------------------------------
#  Database
# ------------------------------------------------------------

def get_db():
    # timeout=10: if another request is mid-write, wait up to 10 seconds
    # instead of failing with 'database is locked'
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def setup_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS services (
            id    INTEGER PRIMARY KEY AUTOINCREMENT,
            name  TEXT NOT NULL,
            price INTEGER NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_name TEXT NOT NULL,
            phone         TEXT NOT NULL,
            service_id    INTEGER NOT NULL,
            date          TEXT NOT NULL,
            status        TEXT NOT NULL DEFAULT 'Pending',
            user_id       INTEGER
        )
    """)

    # older database files do not have the user_id column yet — add it once
    columns = [row[1] for row in conn.execute("PRAGMA table_info(bookings)")]
    if "user_id" not in columns:
        conn.execute("ALTER TABLE bookings ADD COLUMN user_id INTEGER")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            phone         TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id    INTEGER NOT NULL,
            role       TEXT NOT NULL,
            content    TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS escalations (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id       INTEGER,
            complaint     TEXT NOT NULL,
            category      TEXT,
            answers       TEXT,
            candidates    TEXT,
            description   TEXT NOT NULL,
            notes         TEXT,
            contact_name  TEXT,
            contact_phone TEXT,
            status        TEXT NOT NULL DEFAULT 'Open',
            created_at    TEXT NOT NULL DEFAULT (datetime('now')),
            transcript    TEXT
        )
    """)

    # older database files may pre-date the chat transcript column
    escalation_columns = [row[1] for row in conn.execute("PRAGMA table_info(escalations)")]
    if "transcript" not in escalation_columns:
        conn.execute("ALTER TABLE escalations ADD COLUMN transcript TEXT")

    count = conn.execute("SELECT COUNT(*) FROM services").fetchone()[0]
    if count == 0:
        conn.executemany(
            "INSERT INTO services (name, price) VALUES (?, ?)",
            [
                ("Electrician", 1500),
                ("Plumber", 1200),
                ("AC Repair", 3000),
            ],
        )

    conn.commit()
    conn.close()


# ------------------------------------------------------------
#  Pages
# ------------------------------------------------------------

@app.route("/")
def home():
    return send_from_directory("frontend", "index.html")


# ------------------------------------------------------------
#  Auth API  (password based, Lab 05 login form)
# ------------------------------------------------------------

def clean_phone(raw):
    """Keep digits only, so '0300-123 4567' and '03001234567' match."""
    return str(raw).strip().replace(" ", "").replace("-", "")


def current_user():
    """Return the logged-in user's row, or None if nobody is logged in."""
    user_id = session.get("user_id")
    if user_id is None:
        return None
    conn = get_db()
    user = conn.execute(
        "SELECT id, name, phone FROM users WHERE id = ?", (user_id,)
    ).fetchone()
    conn.close()
    return user


@app.route("/api/register", methods=["POST"])
def api_register():
    data = request.get_json(silent=True) or {}

    name = str(data.get("name", "")).strip()
    phone = clean_phone(data.get("phone", ""))
    password = str(data.get("password", ""))

    if len(name) < 2:
        return jsonify({"error": "Please write your full name."}), 400
    if not phone.isdigit() or len(phone) < 10 or len(phone) > 15:
        return jsonify({"error": "Phone number must be 10 to 15 digits."}), 400
    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters."}), 400

    conn = get_db()
    taken = conn.execute(
        "SELECT id FROM users WHERE phone = ?", (phone,)
    ).fetchone()
    if taken is not None:
        conn.close()
        return jsonify({"error": "This phone number is already registered."}), 400

    # the password itself is never stored — only its hash
    cursor = conn.execute(
        "INSERT INTO users (name, phone, password_hash) VALUES (?, ?, ?)",
        (name, phone, generate_password_hash(password)),
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()

    session["user_id"] = user_id   # log the new user in right away
    return jsonify({"id": user_id, "name": name, "phone": phone}), 201


@app.route("/api/login", methods=["POST"])
def api_login():
    data = request.get_json(silent=True) or {}
    phone = clean_phone(data.get("phone", ""))
    password = str(data.get("password", ""))

    conn = get_db()
    user = conn.execute(
        "SELECT * FROM users WHERE phone = ?", (phone,)
    ).fetchone()
    conn.close()

    if user is None or not check_password_hash(user["password_hash"], password):
        # one shared message: do not reveal whether the phone exists
        return jsonify({"error": "Wrong phone number or password."}), 401

    session["user_id"] = user["id"]
    return jsonify({"id": user["id"], "name": user["name"], "phone": user["phone"]})


@app.route("/api/logout", methods=["POST"])
def api_logout():
    session.clear()
    return jsonify({"ok": True})


@app.route("/api/me")
def api_me():
    user = current_user()
    if user is None:
        return jsonify({"user": None})
    return jsonify({"user": dict(user)})


# ------------------------------------------------------------
#  Services API
# ------------------------------------------------------------

@app.route("/api/services")
def api_services():
    conn = get_db()
    rows = conn.execute("SELECT id, name, price FROM services ORDER BY id").fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@app.route("/api/services/<int:service_id>")
def api_service(service_id):
    conn = get_db()
    row = conn.execute(
        "SELECT id, name, price FROM services WHERE id = ?", (service_id,)
    ).fetchone()
    conn.close()
    if row is None:
        return jsonify({"error": "Service not found."}), 404
    return jsonify(dict(row))


# ------------------------------------------------------------
#  Bookings API
# ------------------------------------------------------------

@app.route("/api/bookings", methods=["POST"])
def api_create_booking():
    # the booking always belongs to the logged-in account
    user = current_user()
    if user is None:
        return jsonify({"error": "Please log in first."}), 401

    data = request.get_json(silent=True) or {}

    date = str(data.get("date", "")).strip()
    service_id = data.get("service_id")

    if len(date) != 10:
        return jsonify({"error": "Please pick a date."}), 400

    conn = get_db()
    service = conn.execute(
        "SELECT id FROM services WHERE id = ?", (service_id,)
    ).fetchone()
    if service is None:
        conn.close()
        return jsonify({"error": "That service does not exist."}), 400

    # name and phone come from the account, not from the form,
    # so one user cannot book in someone else's name
    cursor = conn.execute(
        "INSERT INTO bookings (customer_name, phone, service_id, date, status, user_id) "
        "VALUES (?, ?, ?, ?, 'Pending', ?)",
        (user["name"], user["phone"], service_id, date, user["id"]),
    )
    conn.commit()
    booking_id = cursor.lastrowid
    conn.close()

    return jsonify({"id": booking_id, "status": "Pending"}), 201


@app.route("/api/bookings")
def api_list_bookings():
    # only the logged-in user's own bookings — nobody can list another
    # person's bookings by typing their phone number any more
    user = current_user()
    if user is None:
        return jsonify({"error": "Please log in first."}), 401

    conn = get_db()
    rows = conn.execute(
        """
        SELECT b.id, b.customer_name, b.phone, s.name AS service_name,
               b.date, b.status
        FROM bookings b
        JOIN services s ON s.id = b.service_id
        WHERE b.user_id = ?
        ORDER BY b.date
        """,
        (user["id"],),
    ).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@app.route("/api/escalations")
def api_list_escalations():
    """The logged-in user's own escalation cases, newest first."""
    gate = login_required()
    if gate:
        return gate
    user = current_user()

    conn = get_db()
    rows = conn.execute(
        """
        SELECT id, complaint, description, notes, category, status, created_at
        FROM escalations
        WHERE user_id = ?
        ORDER BY id DESC
        """,
        (user["id"],),
    ).fetchall()
    conn.close()
    return jsonify([dict(row) for row in rows])


@app.route("/api/bookings/<int:booking_id>/cancel", methods=["POST"])
def api_cancel_booking(booking_id):
    user = current_user()
    if user is None:
        return jsonify({"error": "Please log in first."}), 401

    conn = get_db()
    cursor = conn.execute(
        "UPDATE bookings SET status = 'Cancelled' WHERE id = ? AND user_id = ?",
        (booking_id, user["id"]),
    )
    conn.commit()
    changed = cursor.rowcount
    conn.close()

    if changed == 0:
        return jsonify({"error": "Booking not found in your account."}), 403
    return jsonify({"id": booking_id, "status": "Cancelled"})


# ------------------------------------------------------------
#  Jev API  (conversational troubleshooting assistant)
#
#  Every route requires a logged-in user. The conversation lives in the
#  messages table (one ongoing conversation per user), so history survives
#  reloads and new logins and can never leak across users.
# ------------------------------------------------------------

MAX_HISTORY_FOR_MODEL = 20   # messages sent to the model (user+assistant)
MAX_TRANSCRIPT_FOR_ESCALATION = 40


def login_required():
    """Return a 401 response when nobody is logged in, else None."""
    if current_user() is None:
        return jsonify({"error": "Please log in first."}), 401
    return None


def _save_message(user_id, role, content):
    conn = get_db()
    conn.execute(
        "INSERT INTO messages (user_id, role, content) VALUES (?, ?, ?)",
        (user_id, role, content),
    )
    conn.commit()
    conn.close()


def _load_messages(user_id, limit=None):
    conn = get_db()
    rows = conn.execute(
        "SELECT role, content, created_at FROM messages WHERE user_id = ? ORDER BY id",
        (user_id,),
    ).fetchall()
    conn.close()
    messages = [dict(row) for row in rows]
    return messages[-limit:] if limit else messages


@app.route("/api/jev/message", methods=["POST"])
def api_jev_message():
    gate = login_required()
    if gate:
        return gate
    user = current_user()

    data = request.get_json(silent=True) or {}
    message = str(data.get("message", "")).strip()
    if not message:
        return jsonify({"error": "Please type a message."}), 400
    if len(message) > 2000:
        message = message[:2000]

    # the user's message is saved first, so the conversation stays intact
    # even if Jev is unavailable and the user retries later
    _save_message(user["id"], "user", message)

    # --- safety gate: deterministic, runs before Jev is called ---
    emergency = jev.fresh_emergency(message)
    if emergency:
        reply_text = emergency["message"]
        scenario_payload = None
        scenario_id = None
        is_emergency = True
    else:
        # --- let Jev (the decision model) judge the conversation so far ---
        history = _load_messages(user["id"], limit=MAX_HISTORY_FOR_MODEL)
        assistant_turns = sum(1 for item in history if item["role"] == "assistant")

        try:
            analysis = jev.analyse(history)
        except jev.JevUnavailable as exc:
            # log the real reason (config missing, timeout, bad response) so
            # server.log can tell us why the user saw "temporarily unavailable"
            app.logger.warning("Jev unavailable: %s", exc)
            return jsonify({
                "error": "Jev is temporarily unavailable. Please try again in a moment."
            }), 503

        last_category = data.get("last_category")
        reply_text, scenario_payload, scenario_id = jev.build_reply(
            analysis, assistant_turns, last_category
        )
        is_emergency = False

    _save_message(user["id"], "assistant", reply_text)

    return jsonify({
        "reply": reply_text,
        "is_emergency": is_emergency,
        "scenario": scenario_payload,
        # the validated ID, so the escalation can carry the right context;
        # the backend re-validates it on escalation anyway
        "scenario_id": scenario_id if not is_emergency else None,
    })


@app.route("/api/jev/history")
def api_jev_history():
    gate = login_required()
    if gate:
        return gate
    user = current_user()
    return jsonify({"messages": _load_messages(user["id"])})


@app.route("/api/jev/reset", methods=["POST"])
def api_jev_reset():
    """Start a fresh conversation (clears only this user's messages)."""
    gate = login_required()
    if gate:
        return gate
    user = current_user()

    conn = get_db()
    conn.execute("DELETE FROM messages WHERE user_id = ?", (user["id"],))
    conn.commit()
    conn.close()
    return jsonify({"ok": True})


@app.route("/api/jev/escalate", methods=["POST"])
def api_jev_escalate():
    gate = login_required()
    if gate:
        return gate
    user = current_user()

    data = request.get_json(silent=True) or {}
    description = str(data.get("description", "")).strip()
    notes = str(data.get("notes", "")).strip()
    scenario_id = data.get("scenario_id")

    history = _load_messages(user["id"])
    complaint = next(
        (item["content"] for item in history if item["role"] == "user"),
        "No complaint text was sent.",
    )

    if len(description) < 5:
        return jsonify({"error": "Please describe the issue in a little more detail."}), 400

    scenario = None
    if scenario_id and scenario_id in ai_kb.SCENARIOS_BY_ID:
        scenario = ai_kb.get_scenario(scenario_id)

    transcript = json.dumps(history[-MAX_TRANSCRIPT_FOR_ESCALATION:])

    conn = get_db()
    cursor = conn.execute(
        """
        INSERT INTO escalations
            (user_id, complaint, category, description, notes, transcript, status)
        VALUES (?, ?, ?, ?, ?, ?, 'Open')
        """,
        (
            user["id"],
            complaint,
            scenario["category"] if scenario else None,
            description,
            notes,
            transcript,
        ),
    )
    conn.commit()
    escalation_id = cursor.lastrowid
    conn.close()

    return jsonify({
        "id": escalation_id,
        "status": "Open",
        "message": "Your case was saved. A technician will review it and contact you.",
    }), 201


# ------------------------------------------------------------

setup_database()

if __name__ == "__main__":
    app.run(debug=True)
