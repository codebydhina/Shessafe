
"""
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
from services.ai_service import (
    ask_safety_assistant,
    compute_safety_analytics,
    EMERGENCY_RESOURCES
)
from services.routing_service import geocode_place, get_safe_routes

load_dotenv()

# -----------------------------
# App Configuration
# -----------------------------
app = Flask(__name__)

IS_VERCEL = os.getenv("VERCEL") == "1"

# Set SECRET_KEY in Vercel Environment Variables.
app.secret_key = os.getenv(
    "SECRET_KEY",
    "dev_fallback_change_in_production"
)

app.config.update(
    MAX_CONTENT_LENGTH=5 * 1024 * 1024,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=IS_VERCEL
)

# Vercel deployment uses a read-only filesystem.
# Therefore, uploads must use the writable /tmp directory.
if IS_VERCEL:
    app.config["UPLOAD_FOLDER"] = "/tmp/shesafe_uploads/evidence"
else:
    app.config["UPLOAD_FOLDER"] = os.path.join(
        app.root_path,
        "static",
        "uploads",
        "evidence"
    )

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "pdf"}

# Create upload directory.
os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

# Initialize database.
init_db()


# -----------------------------
# Auth & Helper Decorators
# -----------------------------
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            if request.path.startswith("/api/"):
                return jsonify({
                    "error": "Authentication required."
                }), 401

            flash("Please log in to access this page.", "error")
            return redirect(url_for("login", next=request.path))

        return f(*args, **kwargs)

    return decorated


def admin_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if session.get("role") != "admin":
            if request.path.startswith("/api/"):
                return jsonify({
                    "error": "Administrator access required."
                }), 403

            flash(
                "Administrator access is required for this section.",
                "error"
            )
            return redirect(url_for("home"))

        return f(*args, **kwargs)

    return decorated


def _allowed_file(filename):
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS
    )


def _mask_reporter_name(name, is_anonymous):
    """Protect reporter privacy on public views."""

    if is_anonymous or not name or name.strip().lower() == "anonymous":
        return "Anonymous"

    parts = name.strip().split()

    if len(parts) == 1:
        return parts[0][0] + "***"

    return f"{parts[0]} {parts[-1][0]}."


def _send_email_notification(to_email, subject, body):
    """Send email alert if SMTP settings are configured."""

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
# ROUTE: Home Page
# -----------------------------
@app.route("/api/health")
def api_health():
    """Verify live backend and database connectivity."""

    row = execute_query(
        "SELECT COUNT(*) AS total FROM incidents",
        fetchone=True
    )

    return jsonify({
        "status": "ok",
        "database": os.getenv("DB_TYPE", "sqlite"),
        "incidents_count": row["total"] if row else 0
    })


@app.route("/")
def home():
    """Display the home page with platform overview."""

    stats = execute_query(
        """
        SELECT
            COUNT(*) AS total,
            SUM(
                CASE WHEN status = 'Verified'
                THEN 1 ELSE 0 END
            ) AS verified
        FROM incidents
        """,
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
            """
            SELECT id, username, email, password_hash, role
            FROM users
            WHERE username = %s OR email = %s
            """,
            (username, username),
            fetchone=True
        )

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            flash(
                f"Welcome back, {user['username']}!",
                "success"
            )

            next_url = (
                request.form.get("next")
                or request.args.get("next")
            )

            if next_url and next_url.startswith("/"):
                return redirect(next_url)

            return redirect(
                url_for(
                    "admin_panel"
                    if user["role"] == "admin"
                    else "dashboard"
                )
            )

        flash(
            "Invalid username/email or password.",
            "error"
        )

    return render_template("auth.html", mode="login")


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if len(username) < 3 or not re.match(
            r"^[a-zA-Z0-9_.-]+$", username
        ):
            flash(
                "Username must be at least 3 characters "
                "(letters, numbers, _, ., -).",
                "error"
            )
            return render_template("auth.html", mode="register")

        if not re.match(
            r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email
        ):
            flash("Please enter a valid email address.", "error")
            return render_template("auth.html", mode="register")

        if len(password) < 6:
            flash(
                "Password must be at least 6 characters long.",
                "error"
            )
            return render_template("auth.html", mode="register")

        existing = execute_query(
            """
            SELECT id FROM users
            WHERE username = %s OR email = %s
            """,
            (username, email),
            fetchone=True
        )

        if existing:
            flash(
                "Username or email is already registered.",
                "error"
            )
            return render_template("auth.html", mode="register")

        user_id = execute_query(
            """
            INSERT INTO users
                (username, email, password_hash, role)
            VALUES (%s, %s, %s, %s)
            """,
            (
                username,
                email,
                generate_password_hash(password),
                "user"
            ),
            commit=True
        )

        session["user_id"] = user_id
        session["username"] = username
        session["role"] = "user"

        flash(
            "Account created successfully! You can now manage "
            "emergency contacts and track reports.",
            "success"
        )

        return redirect(url_for("dashboard"))

    return render_template("auth.html", mode="register")


@app.route("/logout")
def logout():

    session.clear()

    flash("You have been logged out.", "success")

    return redirect(url_for("home"))


# -----------------------------
# ROUTE: Advanced Incident Reporting
# -----------------------------
@app.route("/report", methods=["GET", "POST"])
def report():
    """
    GET  -> Show incident report form.
    POST -> Validate and save submitted incident.
    """

    if request.method == "POST":

        is_anonymous = (
            1 if request.form.get("is_anonymous") == "on"
            else 0
        )

        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        location = request.form.get("location", "").strip()
        incident_type = request.form.get(
            "incident_type", ""
        ).strip()

        severity = request.form.get(
            "severity", "Medium"
        ).strip()

        incident_date = request.form.get(
            "incident_date", ""
        ).strip()

        incident_time = request.form.get(
            "incident_time", ""
        ).strip() or None

        description = request.form.get(
            "description", ""
        ).strip()

        lat_raw = request.form.get("latitude", "").strip()
        lon_raw = request.form.get("longitude", "").strip()

        if is_anonymous:
            name = "Anonymous"

            if not phone:
                phone = "0000000000"

        if (
            not name
            or not phone
            or not location
            or not incident_type
            or not incident_date
        ):
            flash("Please fill in all required fields.", "error")
            return render_template("report.html")

        if severity not in ("Low", "Medium", "High"):
            severity = "Medium"

        # Parse coordinates or geocode location text.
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

        # Handle optional evidence upload.
        evidence_filename = None

        file = request.files.get("evidence")

        if file and file.filename:

            if not _allowed_file(file.filename):
                flash(
                    "Invalid evidence file type. Allowed: "
                    "PNG, JPG, JPEG, WEBP, PDF.",
                    "error"
                )
                return render_template("report.html")

            safe_name = secure_filename(file.filename)

            evidence_filename = (
                f"{uuid.uuid4().hex[:10]}_{safe_name}"
            )

            file.save(
                os.path.join(
                    app.config["UPLOAD_FOLDER"],
                    evidence_filename
                )
            )

        execute_query(
            """
            INSERT INTO incidents
                (
                    user_id,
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
                    status,
                    evidence_filename
                )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s
            )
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
                evidence_filename
            ),
            commit=True
        )

        flash(
            "Your report has been submitted and is pending review. "
            "Thank you for helping keep the community informed.",
            "success"
        )

        return redirect(url_for("report"))

    return render_template("report.html")


# -----------------------------
# ROUTE: AI Safety Analytics Dashboard
# -----------------------------
@app.route("/dashboard")
def dashboard():
    """Show AI-powered safety analytics."""

    incidents = execute_query(
        """
        SELECT
            id,
            name,
            location,
            latitude,
            longitude,
            incident_type,
            severity,
            incident_date,
            incident_time,
            is_anonymous,
            status,
            created_at
        FROM incidents
        WHERE status != 'Rejected'
        ORDER BY incident_date DESC, created_at DESC
        """,
        fetchall=True
    ) or []

    analytics = compute_safety_analytics(incidents)

    # Privacy-safe recent reports.
    recent_reports = []

    for r in incidents[:10]:

        recent_reports.append({
            "id": r["id"],
            "reporter": _mask_reporter_name(
                r["name"],
                r["is_anonymous"]
            ),
            "location": r["location"],
            "incident_type": r["incident_type"],
            "severity": r["severity"],
            "incident_date": r["incident_date"],
            "incident_time": r["incident_time"] or "—",
            "status": r["status"]
        })

    return render_template(
        "dashboard.html",
        analytics=analytics,
        recent_reports=recent_reports,
        total_reports=analytics["total_reports"],
        chart_labels=analytics["category_labels"],
        chart_data=analytics["category_data"]
    )


# -----------------------------
# ROUTE: Smart Safety Heatmap
# -----------------------------
@app.route("/heatmap")
def heatmap():

    return render_template("heatmap.html")


@app.route("/api/incidents")
def api_incidents():
    """Return filtered incident data for the heatmap."""

    category = request.args.get(
        "category", ""
    ).strip()

    status = request.args.get(
        "status", ""
    ).strip()

    date_from = request.args.get(
        "date_from", ""
    ).strip()

    date_to = request.args.get(
        "date_to", ""
    ).strip()

    query = """
        SELECT
            id,
            location,
            latitude,
            longitude,
            incident_type,
            severity,
            incident_date,
            incident_time,
            description,
            is_anonymous,
            status
        FROM incidents
        WHERE status != 'Rejected'
        AND latitude IS NOT NULL
        AND longitude IS NOT NULL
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

    rows = execute_query(
        query,
        tuple(params),
        fetchall=True
    ) or []

    for r in rows:

        r["incident_date"] = str(r["incident_date"])

        r["incident_time"] = (
            str(r["incident_time"])
            if r["incident_time"]
            else ""
        )

        r["description"] = (
            r["description"]
            or "No additional details provided."
        )

    return jsonify({"incidents": rows})


# -----------------------------
# ROUTE: Smart Safe Route Recommendation
# -----------------------------
@app.route("/routes")
def safe_routes_page():

    return render_template("routes.html")


@app.route("/api/safe-routes", methods=["POST"])
def api_safe_routes():
    """Evaluate alternative routes using reported incidents."""

    data = request.get_json(silent=True) or {}

    start = (data.get("start") or "").strip()
    end = (data.get("end") or "").strip()

    if not start or not end:
        return jsonify({
            "error": "Both starting point and destination are required."
        }), 400

    incidents = execute_query(
        """
        SELECT
            id,
            location,
            latitude,
            longitude,
            incident_type,
            severity,
            status
        FROM incidents
        WHERE status != 'Rejected'
        AND latitude IS NOT NULL
        AND longitude IS NOT NULL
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

    return render_template(
        "assistant.html",
        resources=EMERGENCY_RESOURCES
    )


@app.route("/api/chat", methods=["POST"])
def api_chat():
    """Handle AI Safety Assistant chat requests."""

    data = request.get_json(silent=True) or {}

    message = (data.get("message") or "").strip()
    history = data.get("history") or []

    if not message:
        return jsonify({
            "error": "Message cannot be empty."
        }), 400

    if len(message) > 1500:
        return jsonify({
            "error": "Message is too long (max 1500 characters)."
        }), 400

    response = ask_safety_assistant(
        message,
        history=history
    )

    return jsonify(response)


# -----------------------------
# ROUTE: Smart SOS Emergency System
# -----------------------------
@app.route("/sos")
def sos_page():

    contacts = []
    alerts = []

    if "user_id" in session:

        contacts = execute_query(
            """
            SELECT
                id,
                contact_name,
                relationship,
                phone,
                email
            FROM emergency_contacts
            WHERE user_id = %s
            ORDER BY id DESC
            """,
            (session["user_id"],),
            fetchall=True
        ) or []

        alerts = execute_query(
            """
            SELECT
                id,
                latitude,
                longitude,
                status,
                contacts_notified,
                notes,
                created_at
            FROM sos_alerts
            WHERE user_id = %s
            ORDER BY created_at DESC
            LIMIT 5
            """,
            (session["user_id"],),
            fetchall=True
        ) or []

    return render_template(
        "sos.html",
        contacts=contacts,
        alerts=alerts,
        resources=EMERGENCY_RESOURCES
    )


@app.route("/api/sos/contacts", methods=["GET", "POST"])
@login_required
def api_sos_contacts():
    """List or add trusted emergency contacts."""

    if request.method == "GET":

        contacts = execute_query(
            """
            SELECT
                id,
                contact_name,
                relationship,
                phone,
                email
            FROM emergency_contacts
            WHERE user_id = %s
            ORDER BY id DESC
            """,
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
        return jsonify({
            "error": "Contact name, relationship, and phone are required."
        }), 400

    contact_id = execute_query(
        """
        INSERT INTO emergency_contacts
            (user_id, contact_name, relationship, phone, email)
        VALUES (%s, %s, %s, %s, %s)
        """,
        (
            session["user_id"],
            name,
            relationship,
            phone,
            email
        ),
        commit=True
    )

    return jsonify({
        "id": contact_id,
        "message": "Trusted contact added."
    }), 201


@app.route(
    "/api/sos/contacts/<int:contact_id>",
    methods=["DELETE"]
)
@login_required
def api_delete_sos_contact(contact_id):

    execute_query(
        """
        DELETE FROM emergency_contacts
        WHERE id = %s AND user_id = %s
        """,
        (contact_id, session["user_id"]),
        commit=True
    )

    return jsonify({
        "message": "Contact removed."
    })


@app.route("/api/sos/trigger", methods=["POST"])
def api_sos_trigger():
    """Trigger SOS alert and notify saved trusted contacts."""

    data = request.get_json(silent=True) or {}

    lat = data.get("latitude")
    lon = data.get("longitude")

    user_id = session.get("user_id")

    contacts = []
    emails_sent = 0

    if user_id:

        contacts = execute_query(
            """
            SELECT contact_name, phone, email
            FROM emergency_contacts
            WHERE user_id = %s
            """,
            (user_id,),
            fetchall=True
        ) or []

        if lat is not None and lon is not None:
            loc_text = (
                f"https://maps.google.com/?q={lat},{lon}"
            )
        else:
            loc_text = "Location unavailable"

        for c in contacts:

            if c.get("email"):

                sent = _send_email_notification(
                    c["email"],
                    "URGENT: SheSafe Emergency SOS Alert",
                    (
                        f"{session.get('username', 'A SheSafe user')} "
                        "triggered an SOS alert.\n"
                        f"Location: {loc_text}\n"
                        "Please check on them immediately or call 112."
                    )
                )

                if sent:
                    emails_sent += 1

    notes = (
        f"Notified {len(contacts)} trusted contact(s)"
        if contacts
        else "Emergency alert logged "
             "(call 112 for immediate response)"
    )

    if emails_sent > 0:
        notes += (
            f" ({emails_sent} email alert(s) dispatched)"
        )

    alert_id = execute_query(
        """
        INSERT INTO sos_alerts
            (
                user_id,
                latitude,
                longitude,
                status,
                contacts_notified,
                notes
            )
        VALUES (%s, %s, %s, %s, %s, %s)
        """,
        (
            user_id,
            lat,
            lon,
            "Active",
            len(contacts),
            notes
        ),
        commit=True
    )

    return jsonify({
        "alert_id": alert_id,
        "status": "Active",
        "contacts_notified": len(contacts),
        "emails_sent": emails_sent,
        "notes": notes
    }), 201


@app.route("/api/sos/cancel", methods=["POST"])
def api_sos_cancel():
    """Cancel an active SOS alert."""

    data = request.get_json(silent=True) or {}

    alert_id = data.get("alert_id")

    if not alert_id:
        return jsonify({
            "error": "alert_id is required."
        }), 400

    user_id = session.get("user_id")

    if user_id:

        execute_query(
            """
            UPDATE sos_alerts
            SET status = %s, notes = %s
            WHERE id = %s AND user_id = %s
            """,
            (
                "Cancelled",
                "Cancelled by user (accidental activation)",
                alert_id,
                user_id
            ),
            commit=True
        )

    else:

        execute_query(
            """
            UPDATE sos_alerts
            SET status = %s, notes = %s
            WHERE id = %s AND user_id IS NULL
            """,
            (
                "Cancelled",
                "Cancelled by user (accidental activation)",
                alert_id
            ),
            commit=True
        )

    return jsonify({
        "alert_id": alert_id,
        "status": "Cancelled",
        "message": "SOS alert cancelled."
    })


# -----------------------------
# ROUTE: Admin Verification & Report Management
# -----------------------------
@app.route("/admin")
@admin_required
def admin_panel():
    """Manage and verify incident reports."""

    status_filter = request.args.get(
        "status", "All"
    ).strip()

    query = "SELECT * FROM incidents"
    params = []

    if status_filter in (
        "Pending",
        "Verified",
        "Rejected"
    ):
        query += " WHERE status = %s"
        params.append(status_filter)

    query += " ORDER BY created_at DESC"

    reports = execute_query(
        query,
        tuple(params),
        fetchall=True
    ) or []

    return render_template(
        "admin.html",
        reports=reports,
        status_filter=status_filter
    )


@app.route(
    "/api/admin/incidents/<int:incident_id>/status",
    methods=["POST"]
)
@admin_required
def api_admin_update_status(incident_id):

    data = request.get_json(silent=True) or {}

    new_status = (data.get("status") or "").strip()

    if new_status not in (
        "Pending",
        "Verified",
        "Rejected"
    ):
        return jsonify({
            "error": "Invalid status value."
        }), 400

    execute_query(
        """
        UPDATE incidents
        SET status = %s
        WHERE id = %s
        """,
        (new_status, incident_id),
        commit=True
    )

    return jsonify({
        "id": incident_id,
        "status": new_status
    })


# -----------------------------
# Application Entry Point
# -----------------------------
if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", 5000)),
        debug=not IS_VERCEL
    )
