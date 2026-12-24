import os
import tempfile
import pytest

# Use isolated temporary SQLite database for tests
_tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_db.close()
os.environ["DB_TYPE"] = "sqlite"
os.environ["SQLITE_PATH"] = _tmp_db.name
os.environ["SECRET_KEY"] = "test_secret_key"

from app import app
from db import init_db
from services.routing_service import haversine_km, _evaluate_route_safety


@pytest.fixture(scope="module")
def client():
    init_db()
    app.config["TESTING"] = True
    with app.test_client() as c:
        yield c


def test_public_pages_render(client):
    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.get_json()["status"] == "ok"
    assert health.get_json()["incidents_count"] >= 8

    for route in ["/", "/report", "/dashboard", "/heatmap", "/routes", "/assistant", "/sos", "/login", "/register"]:
        resp = client.get(route)
        assert resp.status_code == 200, f"Failed on {route}"


def test_auth_protection(client):
    assert client.get("/api/sos/contacts").status_code == 401
    assert client.get("/admin").status_code == 302
    assert client.post("/api/admin/incidents/1/status", json={"status": "Verified"}).status_code == 403


def test_register_login_and_sos_contacts(client):
    resp = client.post("/register", data={
        "username": "priya_test",
        "email": "priya_test@example.com",
        "password": "Password123"
    }, follow_redirects=True)
    assert resp.status_code == 200

    # Add trusted contact
    c_resp = client.post("/api/sos/contacts", json={
        "contact_name": "Meera",
        "relationship": "Sister",
        "phone": "9876543210",
        "email": "meera@example.com"
    })
    assert c_resp.status_code == 201
    contact_id = c_resp.get_json()["id"]

    # Trigger and cancel SOS
    sos_resp = client.post("/api/sos/trigger", json={"latitude": 12.97, "longitude": 77.59})
    assert sos_resp.status_code == 201
    sos_data = sos_resp.get_json()
    assert sos_data["status"] == "Active"
    assert sos_data["contacts_notified"] == 1

    cancel_resp = client.post("/api/sos/cancel", json={"alert_id": sos_data["alert_id"]})
    assert cancel_resp.status_code == 200
    assert cancel_resp.get_json()["status"] == "Cancelled"

    # Delete contact
    del_resp = client.delete(f"/api/sos/contacts/{contact_id}")
    assert del_resp.status_code == 200


def test_anonymous_report_and_privacy_masking(client):
    resp = client.post("/report", data={
        "is_anonymous": "on",
        "location": "Indiranagar, Bengaluru",
        "latitude": "12.9784",
        "longitude": "77.6408",
        "incident_type": "Harassment",
        "severity": "High",
        "incident_date": "2026-12-20",
        "incident_time": "21:30",
        "description": "Test anonymous report"
    }, follow_redirects=True)
    assert resp.status_code == 200

    api_resp = client.get("/api/incidents?category=Harassment")
    assert api_resp.status_code == 200
    incidents = api_resp.get_json()["incidents"]
    assert len(incidents) >= 1
    # Ensure private phone/name are never exposed in /api/incidents
    for inc in incidents:
        assert "phone" not in inc
        assert "name" not in inc


def test_ai_assistant_chat(client):
    bad = client.post("/api/chat", json={"message": ""})
    assert bad.status_code == 400

    ok = client.post("/api/chat", json={"message": "Tips for taking a cab late at night"})
    assert ok.status_code == 200
    data = ok.get_json()
    assert "reply" in data and len(data["reply"]) > 20


def test_admin_verification_flow(client):
    client.get("/logout")
    login_resp = client.post("/login", data={
        "username": "admin",
        "password": os.getenv("ADMIN_PASSWORD", "Admin@SafeHer2026")
    }, follow_redirects=True)
    assert login_resp.status_code == 200
    assert client.get("/admin").status_code == 200

    upd = client.post("/api/admin/incidents/1/status", json={"status": "Verified"})
    assert upd.status_code == 200
    assert upd.get_json()["status"] == "Verified"


def test_safe_route_scoring_logic(client):
    assert client.post("/api/safe-routes", json={"start": ""}).status_code == 400
    dist = haversine_km(12.9756, 77.6066, 12.9784, 77.6408)
    assert 3.0 < dist < 5.0

    score, nearby = _evaluate_route_safety(
        [[77.6066, 12.9756], [77.6100, 12.9760]],
        [{"id": 1, "location": "MG Road", "incident_type": "Harassment", "severity": "High", "status": "Verified", "latitude": 12.9756, "longitude": 77.6066}]
    )
    assert score < 100
    assert len(nearby) == 1
