"""Unit tests for Phase 0 configuration and FastAPI endpoints."""

from unittest.mock import patch

from fastapi.testclient import TestClient

from backend.config import Settings, get_settings
from backend.main import app

client = TestClient(app)


def test_settings_builds_safe_sqlalchemy_url() -> None:
    """Passwords with special characters are safely encoded via URL.create."""
    settings = Settings(
        db_user="study_app",
        db_password="p@ss:w/ord#123",
        db_host="127.0.0.1",
        db_port=5432,
        db_name="study_companion",
    )
    url = settings.sqlalchemy_url
    assert url.drivername == "postgresql+psycopg"
    assert url.username == "study_app"
    assert url.password == "p@ss:w/ord#123"
    assert url.host == "127.0.0.1"
    assert url.port == 5432
    assert url.database == "study_companion"


def test_get_settings_returns_expected_defaults() -> None:
    """Cached settings expose expected Phase 0 model and app defaults."""
    get_settings.cache_clear()
    settings = get_settings()
    assert settings.app_name == "AI Learning Companion"
    assert settings.ollama_model == "qwen2.5:3b"
    assert settings.embedding_model == "BAAI/bge-small-en-v1.5"


def test_root_endpoint() -> None:
    """GET / returns application name, environment, and running status."""
    response = client.get("/")
    assert response.status_code == 200
    payload = response.json()
    assert payload["application"] == get_settings().app_name
    assert payload["status"] == "running"
    assert payload["phase"] == "Phase 0"


def test_health_endpoint() -> None:
    """GET /health confirms backend service availability."""
    response = client.get("/health")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["service"] == "backend"


def test_database_health_endpoint_success() -> None:
    """GET /health/database returns HTTP 200 when database connectivity succeeds."""
    with patch(
        "backend.main.check_database_connection",
        return_value=(True, "Database connection successful."),
    ):
        response = client.get("/health/database")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"


def test_database_health_endpoint_failure_hides_secrets() -> None:
    """GET /health/database returns HTTP 503 and hides internal credentials on failure."""
    with patch(
        "backend.main.check_database_connection",
        return_value=(False, "Database connection unavailable."),
    ):
        response = client.get("/health/database")
    assert response.status_code == 503
    payload = response.json()
    assert payload["status"] == "error"
    assert payload["database"] == "unavailable"
    assert "password" not in str(payload).lower()
