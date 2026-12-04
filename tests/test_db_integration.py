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


def test_postgresql_phase3_tables_and_alembic_head() -> None:
    """Verify Phase 3 tables and alembic head 0002_phase3 exist cleanly in PostgreSQL."""
    from sqlalchemy import text

    tables = set(inspect(engine).get_table_names())
    assert {
        "documents",
        "document_chunks",
        "vector_index_metadata",
        "chat_conversations",
        "chat_messages",
        "message_citations",
        "tutor_feedback",
        "learning_interactions",
    }.issubset(tables)

    with engine.connect() as conn:
        rev = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    assert rev == "0002_phase3"


def test_alembic_migrations_clean_isolated_sqlite(tmp_path) -> None:
    """Verify Alembic migrations 0001_phase2 -> 0002_phase3 succeed on a fresh database."""
    from pathlib import Path
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine

    db_path = tmp_path / "alembic_isolated.db"
    alembic_cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")

    command.upgrade(alembic_cfg, "0002_phase3")
    iso_engine = create_engine(f"sqlite:///{db_path}")
    try:
        tables = set(inspect(iso_engine).get_table_names())
        assert {
            "students",
            "student_profiles",
            "questions",
            "documents",
            "document_chunks",
            "vector_index_metadata",
            "chat_conversations",
            "chat_messages",
            "message_citations",
            "tutor_feedback",
            "learning_interactions",
        }.issubset(tables)
    finally:
        iso_engine.dispose()


def test_database_health_endpoint_live() -> None:
    """Verify GET /health/database against the live PostgreSQL database."""
    client = TestClient(app)
    response = client.get("/health/database")
    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "ok"
    assert payload["database"] == "connected"
