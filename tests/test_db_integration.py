"""Integration tests verifying real PostgreSQL and FastAPI database health."""

from fastapi.testclient import TestClient

from backend.config import get_settings
from backend.database import check_database_connection
from backend.main import app


def test_postgresql_select_one_integration() -> None:
    """Verify real PostgreSQL connectivity using the configured application user."""
    settings = get_settings()
    assert settings.db_user != "postgres", "Application must not connect as postgres superuser."
    ok, message = check_database_connection()
    assert ok is True, f"PostgreSQL check failed: {message}"


def test_database_health_endpoint_live() -> None:
    """Verify GET /health/database against the live PostgreSQL database."""
    client = TestClient(app)
    response = client.get("/health/database")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
