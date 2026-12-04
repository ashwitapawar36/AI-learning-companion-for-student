"""Integration tests verifying real PostgreSQL and FastAPI database health."""

from fastapi.testclient import TestClient
from sqlalchemy import inspect

from backend.config import get_settings
from backend.database import check_database_connection, engine
from backend.main import app


def test_postgresql_select_one_integration() -> None:
    """Verify real PostgreSQL connectivity using the configured application user."""
    settings = get_settings()
    assert settings.db_user != "postgres", "Application must not connect as postgres superuser."
    ok, message = check_database_connection()
    assert ok is True, f"PostgreSQL check failed: {message}"


def test_postgresql_phase1_tables_exist() -> None:
    """Verify Phase 1 tables exist in PostgreSQL without altering any data."""
    tables = set(inspect(engine).get_table_names())
    assert {"students", "student_profiles", "revoked_tokens"}.issubset(tables)


def test_database_health_endpoint_live() -> None:
    """Verify GET /health/database against the live PostgreSQL database."""
    client = TestClient(app)
    response = client.get("/health/database")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
