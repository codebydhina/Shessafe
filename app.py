"""
<<<<<<< HEAD
SheSafe - Women Safety Analytics Platform
-----------------------------------------
Upgraded Flask application featuring:
1. AI Safety Assistant (/assistant, /api/chat)
2. AI Safety Analytics (/dashboard)
3. Smart Safety Heatmap (/heatmap, /api/incidents)
4. Smart Safe Route Recommendation (/routes, /api/safe-routes)
5. Smart SOS Emergency System (/sos, /api/sos/*)
6. Advanced Incident Reporting & Admin Verification (/report, /admin)
"""

import os
import re
import uuid
import smtplib
from email.message import EmailMessage
from functools import wraps
from dotenv import load_dotenv
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, jsonify
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

from db import execute_query, init_db
from services.ai_service import ask_safety_assistant, compute_safety_analytics, EMERGENCY_RESOURCES
from services.routing_service import geocode_place, get_safe_routes

load_dotenv()

# -----------------------------
# App Configuration
# -----------------------------
app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "dev_fallback_change_in_production")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024  # 5 MB upload limit
app.config["UPLOAD_FOLDER"] = os.path.join(app.root_path, "static", "uploads", "evidence")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "pdf"}

os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)
init_db()


# -----------------------------
# Auth & Helper Decorators
# -----------------------------
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({"error": "Authentication required."}), 401
            flash("Please log in to access this page.", "error")
            return redirect(url_for("login", next=request.path))
        return f(*args, **kwargs)
    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            if request.path.startswith("/api/"):
                return jsonify({"error": "Administrator access required."}), 403
            flash("Administrator access is required for this section.", "error")
            return redirect(url_for("home"))
        return f(*args, **kwargs)
    return decorated


def _allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _mask_reporter_name(name, is_anonymous):
    """Protect reporter privacy on public views."""
    if is_anonymous or not name or name.strip().lower() == "anonymous":
        return "Anonymous"
    parts = name.strip().split()
    if len(parts) == 1:
        return parts[0][0] + "***"
    return f"{parts[0]} {parts[-1][0]}."


def _send_email_notification(to_email, subject, body):
    """Send real email alert if SMTP settings are configured in environment."""
    host = os.getenv("SMTP_HOST", "").strip()
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    port = int(os.getenv("SMTP_PORT", "587"))
    if not host or not user or not password or not to_email:
        return False
    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = user
        msg["To"] = to_email
        msg.set_content(body)
        with smtplib.SMTP(host, port, timeout=10) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        return True
    except Exception:
        return False


# -----------------------------
# ROUTE: Home Page (Preserved & Upgraded)
# -----------------------------
@app.route("/api/health")
def api_health():
    """Verify live backend and database connectivity."""
    row = execute_query("SELECT COUNT(*) AS total FROM incidents", fetchone=True)
    return jsonify({
        "status": "ok",
        "database": os.getenv("DB_TYPE", "sqlite"),
        "incidents_count": row["total"] if row else 0
    })


@app.route("/")
def home():
    """Display the home page with platform overview and quick access to all features."""
    stats = execute_query(
        "SELECT COUNT(*) AS total, SUM(CASE WHEN status = 'Verified' THEN 1 ELSE 0 END) AS verified FROM incidents",
        fetchone=True
    ) or {"total": 0, "verified": 0}
    return render_template("home.html", stats=stats)


# -----------------------------
# ROUTES: Authentication
# -----------------------------
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        user = execute_query(
            "SELECT id, username, email, password_hash, role FROM users WHERE username = %s OR email = %s",
            (username, username),
            fetchone=True
        )
        if user and check_password_hash(user["password_hash"], password):
            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]
            flash(f"Welcome back, {user['username']}!", "success")
            next_url = request.form.get("next") or request.args.get("next")
            if next_url and next_url.startswith("/"):
                return redirect(next_url)
            return redirect(url_for("admin_panel" if user["role"] == "admin" else "dashboard"))

        flash("Invalid username/email or password.", "error")

    return render_template("auth.html", mode="login")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if len(username) < 3 or not re.match(r"^[a-zA-Z0-9_.-]+$", username):
            flash("Username must be at least 3 characters (letters, numbers, _, ., -).", "error")
            return render_template("auth.html", mode="register")
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
            flash("Please enter a valid email address.", "error")
            return render_template("auth.html", mode="register")
        if len(password) < 6:
            flash("Password must be at least 6 characters long.", "error")
            return render_template("auth.html", mode="register")

        existing = execute_query(
            "SELECT id FROM users WHERE username = %s OR email = %s",
            (username, email),
            fetchone=True
        )
        if existing:
            flash("Username or email is already registered.", "error")
            return render_template("auth.html", mode="register")

        user_id = execute_query(
            "INSERT INTO users (username, email, password_hash, role) VALUES (%s, %s, %s, %s)",
            (username, email, generate_password_hash(password), "user"),
            commit=True
        )
        session["user_id"] = user_id
        session["username"] = username
        session["role"] = "user"
        flash("Account created successfully! You can now manage emergency contacts and track reports.", "success")
        return redirect(url_for("dashboard"))

    return render_template("auth.html", mode="register")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("home"))


# -----------------------------
# ROUTE: Advanced Incident Reporting (Preserved & Upgraded)
# -----------------------------
@app.route("/report", methods=["GET", "POST"])
def report():
    """
    GET  -> Show the upgraded incident report form with map picker & evidence upload
    POST -> Validate and save the submitted incident securely
    """
    if request.method == "POST":
        is_anonymous = 1 if request.form.get("is_anonymous") == "on" else 0
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        location = request.form.get("location", "").strip()
        incident_type = request.form.get("incident_type", "").strip()
        severity = request.form.get("severity", "Medium").strip()
        incident_date = request.form.get("incident_date", "").strip()
        incident_time = request.form.get("incident_time", "").strip() or None
        description = request.form.get("description", "").strip()
        lat_raw = request.form.get("latitude", "").strip()
        lon_raw = request.form.get("longitude", "").strip()

        if is_anonymous:
            name = "Anonymous"
            if not phone:
                phone = "0000000000"

        if not name or not phone or not location or not incident_type or not incident_date:
            flash("Please fill in all required fields.", "error")
            return render_template("report.html")

        if severity not in ("Low", "Medium", "High"):
            severity = "Medium"

        # Parse coordinates or geocode location text
        latitude = None
        longitude = None
        try:
            if lat_raw and lon_raw:
                latitude = float(lat_raw)
                longitude = float(lon_raw)
        except ValueError:
            latitude, longitude = None, None

        if latitude is None or longitude is None:
            geo = geocode_place(location)
            if geo:
                latitude, longitude, _ = geo

        # Handle optional evidence upload safely
        evidence_filename = None
        file = request.files.get("evidence")
        if file and file.filename:
            if not _allowed_file(file.filename):
                flash("Invalid evidence file type. Allowed: PNG, JPG, JPEG, WEBP, PDF.", "error")
                return render_template("report.html")
            safe_name = secure_filename(file.filename)
            evidence_filename = f"{uuid.uuid4().hex[:10]}_{safe_name}"
            file.save(os.path.join(app.config["UPLOAD_FOLDER"], evidence_filename))

        execute_query(
            """
            INSERT INTO incidents
                (user_id, name, phone, location, latitude, longitude, incident_type,
                 severity, incident_date, incident_time, description, is_anonymous, status, evidence_filename)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                session.get("user_id"),
                name,
                phone,
                location,
                latitude,
                longitude,
                incident_type,
                severity,
                incident_date,
                incident_time,
                description,
                is_anonymous,
                "Pending",
                evidence_filename,
            ),
            commit=True,
        )

        flash("Your report has been submitted and is pending review. Thank you for helping keep the community informed.", "success")
        return redirect(url_for("report"))

    return render_template("report.html")


# -----------------------------
# ROUTE: AI Safety Analytics Dashboard (Preserved & Upgraded)
# -----------------------------
@app.route("/dashboard")
def dashboard():
    """Show AI-powered safety analytics: category, location, time-of-day, trends, and insights."""
    incidents = execute_query(
        """
        SELECT id, name, location, latitude, longitude, incident_type, severity,
               incident_date, incident_time, is_anonymous, status, created_at
        FROM incidents
        WHERE status != 'Rejected'
        ORDER BY incident_date DESC, created_at DESC
        """,
        fetchall=True
    ) or []

    analytics = compute_safety_analytics(incidents)

    # Privacy-safe recent reports (never expose phone or full non-anonymous name publicly)
    recent_reports = []
    for r in incidents[:10]:
        recent_reports.append({
            "id": r["id"],
            "reporter": _mask_reporter_name(r["name"], r["is_anonymous"]),
            "location": r["location"],
            "incident_type": r["incident_type"],
            "severity": r["severity"],
            "incident_date": r["incident_date"],
            "incident_time": r["incident_time"] or "—",
            "status": r["status"],
        })

    return render_template(
        "dashboard.html",
        analytics=analytics,
        recent_reports=recent_reports,
        total_reports=analytics["total_reports"],
        chart_labels=analytics["category_labels"],
        chart_data=analytics["category_data"],
    )


# -----------------------------
# ROUTE: Smart Safety Heatmap
# -----------------------------
@app.route("/heatmap")
def heatmap():
    """Render the interactive Leaflet Smart Safety Heatmap page."""
    return render_template("heatmap.html")


@app.route("/api/incidents")
def api_incidents():
    """Return filtered, privacy-safe incident data for the Smart Safety Heatmap."""
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()
    date_from = request.args.get("date_from", "").strip()
    date_to = request.args.get("date_to", "").strip()

    query = """
        SELECT id, location, latitude, longitude, incident_type, severity,
               incident_date, incident_time, description, is_anonymous, status
        FROM incidents
        WHERE status != 'Rejected' AND latitude IS NOT NULL AND longitude IS NOT NULL
    """
    params = []

    if category and category != "All":
        query += " AND incident_type = %s"
        params.append(category)
    if status and status in ("Verified", "Pending"):
        query += " AND status = %s"
        params.append(status)
    if date_from:
        query += " AND incident_date >= %s"
        params.append(date_from)
    if date_to:
        query += " AND incident_date <= %s"
        params.append(date_to)

    query += " ORDER BY incident_date DESC"
    rows = execute_query(query, tuple(params), fetchall=True) or []

    # Format safely for frontend
    for r in rows:
        r["incident_date"] = str(r["incident_date"])
        r["incident_time"] = str(r["incident_time"]) if r["incident_time"] else ""
        r["description"] = r["description"] or "No additional details provided."
    return jsonify({"incidents": rows})


# -----------------------------
# ROUTE: Smart Safe Route Recommendation
# -----------------------------
@app.route("/routes")
def safe_routes_page():
    """Render the Smart Safe Route Recommendation page."""
    return render_template("routes.html")


@app.route("/api/safe-routes", methods=["POST"])
def api_safe_routes():
    """Compute alternative routes and evaluate safety based on reported incidents."""
    data = request.get_json(silent=True) or {}
    start = (data.get("start") or "").strip()
    end = (data.get("end") or "").strip()

    if not start or not end:
        return jsonify({"error": "Both starting point and destination are required."}), 400

    incidents = execute_query(
        """
        SELECT id, location, latitude, longitude, incident_type, severity, status
        FROM incidents
        WHERE status != 'Rejected' AND latitude IS NOT NULL AND longitude IS NOT NULL
        """,
        fetchall=True
    ) or []

    result = get_safe_routes(start, end, incidents)
    if "error" in result:
        return jsonify(result), 400
    return jsonify(result)


# -----------------------------
# ROUTE: AI Safety Assistant
# -----------------------------
@app.route("/assistant")
def assistant():
    """Render the AI Safety Assistant chat interface."""
    return render_template("assistant.html", resources=EMERGENCY_RESOURCES)


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Handle AI Safety Assistant chat requests securely via Flask backend."""
    data = request.get_json(silent=True) or {}
    message = (data.get("message") or "").strip()
    history = data.get("history") or []

    if not message:
        return jsonify({"error": "Message cannot be empty."}), 400
    if len(message) > 1500:
        return jsonify({"error": "Message is too long (max 1500 characters)."}), 400

    response = ask_safety_assistant(message, history=history)
    return jsonify(response)


# -----------------------------
# ROUTE: Smart SOS Emergency System
# -----------------------------
@app.route("/sos")
def sos_page():
    """Render the Smart SOS Emergency System page."""
    contacts = []
    alerts = []
    if "user_id" in session:
        contacts = execute_query(
            "SELECT id, contact_name, relationship, phone, email FROM emergency_contacts WHERE user_id = %s ORDER BY id DESC",
            (session["user_id"],),
            fetchall=True
        ) or []
        alerts = execute_query(
            "SELECT id, latitude, longitude, status, contacts_notified, notes, created_at FROM sos_alerts WHERE user_id = %s ORDER BY created_at DESC LIMIT 5",
            (session["user_id"],),
            fetchall=True
        ) or []
    return render_template("sos.html", contacts=contacts, alerts=alerts, resources=EMERGENCY_RESOURCES)


@app.route("/api/sos/contacts", methods=["GET", "POST"])
@login_required
def api_sos_contacts():
    """List or add trusted emergency contacts for the logged-in user."""
    if request.method == "GET":
        contacts = execute_query(
            "SELECT id, contact_name, relationship, phone, email FROM emergency_contacts WHERE user_id = %s ORDER BY id DESC",
            (session["user_id"],),
            fetchall=True
        ) or []
        return jsonify({"contacts": contacts})

    data = request.get_json(silent=True) or {}
    name = (data.get("contact_name") or "").strip()
    relationship = (data.get("relationship") or "").strip()
    phone = (data.get("phone") or "").strip()
    email = (data.get("email") or "").strip() or None

    if not name or not relationship or not phone:
        return jsonify({"error": "Contact name, relationship, and phone are required."}), 400

    contact_id = execute_query(
        "INSERT INTO emergency_contacts (user_id, contact_name, relationship, phone, email) VALUES (%s, %s, %s, %s, %s)",
        (session["user_id"], name, relationship, phone, email),
        commit=True
    )
    return jsonify({"id": contact_id, "message": "Trusted contact added."}), 201


@app.route("/api/sos/contacts/<int:contact_id>", methods=["DELETE"])
@login_required
def api_delete_sos_contact(contact_id):
    execute_query(
        "DELETE FROM emergency_contacts WHERE id = %s AND user_id = %s",
        (contact_id, session["user_id"]),
        commit=True
    )
    return jsonify({"message": "Contact removed."})


@app.route("/api/sos/trigger", methods=["POST"])
def api_sos_trigger():
    """Trigger an SOS emergency alert and notify saved trusted contacts."""
    data = request.get_json(silent=True) or {}
    lat = data.get("latitude")
    lon = data.get("longitude")
    user_id = session.get("user_id")

    contacts = []
    emails_sent = 0
    if user_id:
        contacts = execute_query(
            "SELECT contact_name, phone, email FROM emergency_contacts WHERE user_id = %s",
            (user_id,),
            fetchall=True
        ) or []
        loc_text = f"https://maps.google.com/?q={lat},{lon}" if (lat is not None and lon is not None) else "Location unavailable"
        for c in contacts:
            if c.get("email"):
                sent = _send_email_notification(
                    c["email"],
                    "URGENT: SheSafe Emergency SOS Alert",
                    f"{session.get('username', 'A SheSafe user')} triggered an SOS alert.\nLocation: {loc_text}\nPlease check on them immediately or call 112."
                )
                if sent:
                    emails_sent += 1

    notes = f"Notified {len(contacts)} trusted contact(s)" if contacts else "Emergency alert logged (call 112 for immediate response)"
    if emails_sent > 0:
        notes += f" ({emails_sent} email alert(s) dispatched)"

    alert_id = execute_query(
        "INSERT INTO sos_alerts (user_id, latitude, longitude, status, contacts_notified, notes) VALUES (%s, %s, %s, %s, %s, %s)",
        (user_id, lat, lon, "Active", len(contacts), notes),
        commit=True
    )

    return jsonify({
        "alert_id": alert_id,
        "status": "Active",
        "contacts_notified": len(contacts),
        "emails_sent": emails_sent,
        "notes": notes,
    }), 201


@app.route("/api/sos/cancel", methods=["POST"])
def api_sos_cancel():
    """Cancel an active SOS alert (accidental activation cancellation)."""
    data = request.get_json(silent=True) or {}
    alert_id = data.get("alert_id")
    if not alert_id:
        return jsonify({"error": "alert_id is required."}), 400

    user_id = session.get("user_id")
    if user_id:
        execute_query(
            "UPDATE sos_alerts SET status = %s, notes = %s WHERE id = %s AND user_id = %s",
            ("Cancelled", "Cancelled by user (accidental activation)", alert_id, user_id),
            commit=True
        )
    else:
        execute_query(
            "UPDATE sos_alerts SET status = %s, notes = %s WHERE id = %s AND user_id IS NULL",
            ("Cancelled", "Cancelled by user (accidental activation)", alert_id),
            commit=True
        )

    return jsonify({"alert_id": alert_id, "status": "Cancelled", "message": "SOS alert cancelled."})


# -----------------------------
# ROUTE: Admin Verification & Report Management
# -----------------------------
@app.route("/admin")
@admin_required
def admin_panel():
    """Allow administrators to verify, reject, and manage incident reports."""
    status_filter = request.args.get("status", "All").strip()
    query = "SELECT * FROM incidents"
    params = []
    if status_filter in ("Pending", "Verified", "Rejected"):
        query += " WHERE status = %s"
        params.append(status_filter)
    query += " ORDER BY created_at DESC"

    reports = execute_query(query, tuple(params), fetchall=True) or []
    return render_template("admin.html", reports=reports, status_filter=status_filter)


@app.route("/api/admin/incidents/<int:incident_id>/status", methods=["POST"])
@admin_required
def api_admin_update_status(incident_id):
    data = request.get_json(silent=True) or {}
    new_status = (data.get("status") or "").strip()
    if new_status not in ("Pending", "Verified", "Rejected"):
        return jsonify({"error": "Invalid status value."}), 400

    execute_query(
        "UPDATE incidents SET status = %s WHERE id = %s",
        (new_status, incident_id),
        commit=True
    )
    return jsonify({"id": incident_id, "status": new_status})


if __name__ == "__main__":
    app.run(debug=True)
=======
ShesSafe - Women Safety Analytics App
Backend (Flask) - serves API data only, no database required.

Run with:  python app.py
Then open index.html in your browser (or use the "Live Server" VS Code extension).
"""

from flask import Flask, jsonify, request
from flask_cors import CORS
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime, timedelta
import random

app = Flask(__name__)
CORS(app)  # allow index.html (opened as a file / on a different port) to call this API

# ---------------------------------------------------------------------------
# In-memory "database" (mini project -> no real DB needed)
# ---------------------------------------------------------------------------

# username -> { "name": str, "password_hash": str }
USERS = {}

ZONES = [
    {"id": 1, "name": "MG Road",        "lat": 12.9762, "lng": 77.6033, "score": 78},
    {"id": 2, "name": "Koramangala",    "lat": 12.9352, "lng": 77.6245, "score": 85},
    {"id": 3, "name": "Whitefield",     "lat": 12.9698, "lng": 77.7500, "score": 62},
    {"id": 4, "name": "Indiranagar",    "lat": 12.9719, "lng": 77.6412, "score": 74},
    {"id": 5, "name": "Electronic City","lat": 12.8452, "lng": 77.6602, "score": 55},
    {"id": 6, "name": "Jayanagar",      "lat": 12.9308, "lng": 77.5838, "score": 88},
]

INCIDENT_TYPES = ["Harassment", "Stalking", "Unsafe Lighting", "Theft", "Suspicious Activity"]

INCIDENTS = [
    {"id": 1, "type": "Harassment",         "zone": "Whitefield",      "severity": "High",
     "description": "Reported near bus stop late evening.", "time": (datetime.now() - timedelta(days=1)).isoformat()},
    {"id": 2, "type": "Unsafe Lighting",    "zone": "Electronic City", "severity": "Medium",
     "description": "Street lights not working on main road.", "time": (datetime.now() - timedelta(days=2)).isoformat()},
    {"id": 3, "type": "Suspicious Activity","zone": "MG Road",         "severity": "Low",
     "description": "Unknown person following at a distance.", "time": (datetime.now() - timedelta(hours=10)).isoformat()},
]

# a fixed simulated path (lat, lng points) used for the "Live Location" demo
LIVE_PATH = [
    {"lat": 12.9716, "lng": 77.5946},
    {"lat": 12.9726, "lng": 77.5978},
    {"lat": 12.9740, "lng": 77.6010},
    {"lat": 12.9755, "lng": 77.6050},
    {"lat": 12.9770, "lng": 77.6090},
    {"lat": 12.9790, "lng": 77.6130},
]
_live_index = {"step": 0}


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/api/health")
def health():
    return jsonify({"status": "ok", "message": "ShesSafe backend running"})


# ---------------------------------------------------------------------------
# Auth (mini project version — in-memory users, hashed passwords, no sessions/JWT)
# ---------------------------------------------------------------------------

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(force=True) or {}
    username = (data.get("username") or "").strip().lower()
    name = (data.get("name") or "").strip()
    password = data.get("password") or ""

    if not username or not name or not password:
        return jsonify({"error": "Name, username and password are all required."}), 400
    if username in USERS:
        return jsonify({"error": "That username is already taken."}), 409
    if len(password) < 4:
        return jsonify({"error": "Password must be at least 4 characters."}), 400

    USERS[username] = {"name": name, "password_hash": generate_password_hash(password)}
    return jsonify({"username": username, "name": name}), 201


@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(force=True) or {}
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""

    user = USERS.get(username)
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Invalid username or password."}), 401

    return jsonify({"username": username, "name": user["name"]})


@app.route("/api/zones")
def get_zones():
    """Safety score per area, used to color the map."""
    return jsonify(ZONES)


@app.route("/api/incidents", methods=["GET", "POST"])
def incidents():
    if request.method == "POST":
        data = request.get_json(force=True) or {}
        new_incident = {
            "id": len(INCIDENTS) + 1,
            "type": data.get("type", "Other"),
            "zone": data.get("zone", "Unknown"),
            "severity": data.get("severity", "Low"),
            "description": data.get("description", ""),
            "time": datetime.now().isoformat(),
        }
        INCIDENTS.insert(0, new_incident)

        # nudge the affected zone's safety score down a little when a report comes in
        for z in ZONES:
            if z["name"] == new_incident["zone"]:
                drop = {"High": 6, "Medium": 3, "Low": 1}.get(new_incident["severity"], 1)
                z["score"] = max(10, z["score"] - drop)

        return jsonify(new_incident), 201

    return jsonify(INCIDENTS)


@app.route("/api/analytics")
def analytics():
    """Aggregated stats computed on the fly from current data."""
    total = len(INCIDENTS)

    by_type = {}
    for inc in INCIDENTS:
        by_type[inc["type"]] = by_type.get(inc["type"], 0) + 1

    safest = max(ZONES, key=lambda z: z["score"])
    riskiest = min(ZONES, key=lambda z: z["score"])

    # simulated 7-day safety trend (kept stable per run using a seeded random)
    rnd = random.Random(42)
    trend = []
    base = sum(z["score"] for z in ZONES) / len(ZONES)
    for i in range(7):
        day = (datetime.now() - timedelta(days=6 - i)).strftime("%a")
        trend.append({"day": day, "score": round(base + rnd.uniform(-6, 6), 1)})

    return jsonify({
        "total_incidents": total,
        "by_type": by_type,
        "safest_zone": safest["name"],
        "safest_score": safest["score"],
        "riskiest_zone": riskiest["name"],
        "riskiest_score": riskiest["score"],
        "avg_score": round(base, 1),
        "trend": trend,
    })


@app.route("/api/location/simulate")
def simulate_location():
    """Returns the next point along a fixed demo path, looping.
    The frontend polls this to fake 'live' location sharing."""
    step = _live_index["step"] % len(LIVE_PATH)
    point = LIVE_PATH[step]
    _live_index["step"] += 1
    return jsonify({"lat": point["lat"], "lng": point["lng"], "step": step, "timestamp": datetime.now().isoformat()})


@app.route("/api/location/reset", methods=["POST"])
def reset_location():
    _live_index["step"] = 0
    return jsonify({"status": "reset"})


if __name__ == "__main__":
    print("ShesSafe backend running on http://127.0.0.1:5000")
    app.run(debug=True, port=5000)
>>>>>>> bfeb17e56cfcaa3573bf67a05bb01cd70e379903
