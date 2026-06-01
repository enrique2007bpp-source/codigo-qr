import os
import tempfile
from pathlib import Path

from argon2 import PasswordHasher

os.environ.setdefault("ADMIN_PASSWORD_HASH", PasswordHasher().hash("TestPass!2026"))

from inventory_app import create_app


def make_client():
    tmpdir = tempfile.TemporaryDirectory()
    data_dir = Path(tmpdir.name)
    os.environ["DATA_PATH"] = str(data_dir / "equipment.json")
    os.environ["BACKUP_DIR"] = str(data_dir / "backups")
    os.environ["AUDIT_LOG_PATH"] = str(data_dir / "audit.log")
    os.environ["PUBLIC_FRONTEND_BASE_URL"] = "https://misistema.com"
    app = create_app({"TESTING": True, "SESSION_COOKIE_SECURE": False})
    return app.test_client(), tmpdir


def login(client):
    response = client.post(
        "/api/login",
        json={"username": "admin", "password": "TestPass!2026"},
    )
    assert response.status_code == 200
    return response.get_json()["data"]["csrf_token"]


def test_crud_flow():
    client, tmpdir = make_client()
    try:
        csrf = login(client)
        response = client.post(
            "/api/equipment",
            json={"id": "P108", "fields": {"RAM": "16GB DDR5", "CPU": "Intel i5"}},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 201
        assert response.get_json()["data"]["qr_url"] == "https://misistema.com/P108"

        response = client.get("/api/equipment/P108")
        assert response.status_code == 200
        assert response.get_json()["data"]["fields"]["RAM"] == "16GB DDR5"

        response = client.put(
            "/api/equipment/P108",
            json={"fields": {"Serial Number": "LAB-001"}},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 200
        assert response.get_json()["data"]["fields"]["Serial Number"] == "LAB-001"

        response = client.delete("/api/equipment/P108", headers={"X-CSRF-Token": csrf})
        assert response.status_code == 204
    finally:
        tmpdir.cleanup()


def test_requires_authentication():
    client, tmpdir = make_client()
    try:
        response = client.get("/api/equipment/P108")
        assert response.status_code == 401
    finally:
        tmpdir.cleanup()


def test_rejects_unsafe_field_names():
    client, tmpdir = make_client()
    try:
        csrf = login(client)
        response = client.post(
            "/api/equipment",
            json={"id": "P108", "fields": {"$where": "bad"}},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 422
    finally:
        tmpdir.cleanup()
