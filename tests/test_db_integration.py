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
    """Verify Phase 1 and Phase 2 tables exist in PostgreSQL without altering any data."""
    tables = set(inspect(engine).get_table_names())
    assert {
        "students",
        "student_profiles",
        "revoked_tokens",
        "subjects",
        "topics",
        "questions",
        "assessment_sessions",
        "assessment_responses",
        "assessment_results",
        "learning_recommendations",
        "alembic_version",
    }.issubset(tables)


def test_postgresql_demo_question_bank_seeded() -> None:
    """Verify demonstration subjects, topics, and >= 225 questions exist in PostgreSQL."""
    from sqlalchemy import text

    with engine.connect() as conn:
        subj_count = conn.execute(text("SELECT COUNT(*) FROM subjects")).scalar_one()
        topic_count = conn.execute(text("SELECT COUNT(*) FROM topics")).scalar_one()
        q_count = conn.execute(text("SELECT COUNT(*) FROM questions")).scalar_one()
    assert subj_count >= 5
    assert topic_count >= 15
    assert q_count >= 225


def test_database_health_endpoint_live() -> None:
    """Verify GET /health/database against the live PostgreSQL database."""
    client = TestClient(app)
    response = client.get("/health/database")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
