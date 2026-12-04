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
    assert rev == "0004_final_mentor"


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



def test_postgresql_phase4_tables_and_curated_resources() -> None:
    """Verify all 14 Phase 4 tables (33 total) and >= 12 curated learning resources exist in PostgreSQL."""
    from sqlalchemy import text

    tables = set(inspect(engine).get_table_names())
    phase4_tables = {
        "academic_goals",
        "study_availability",
        "study_plans",
        "study_plan_activities",
        "learning_resources",
        "saved_resources",
        "resource_recommendations",
        "practice_questions",
        "practice_sessions",
        "practice_responses",
        "revision_schedules",
        "revision_history",
        "study_sessions",
        "study_reminders",
    }
    assert phase4_tables.issubset(tables)
    assert len(tables) >= 33

    with engine.connect() as conn:
        curated_count = conn.execute(
            text("SELECT COUNT(*) FROM learning_resources WHERE created_by_student_id IS NULL AND is_active = true")
        ).scalar_one()
    assert curated_count >= 12


def test_alembic_0003_phase4_upgrade_and_pg_constraints_isolated(tmp_path) -> None:
    """Verify clean Alembic 0003_phase4 SQLite upgrade + PostgreSQL isolated schema constraints/cascades."""
    from datetime import date
    from pathlib import Path

    import pytest
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, text
    from sqlalchemy.exc import IntegrityError
    from sqlalchemy.orm import sessionmaker

    from backend.database import Base
    from backend.models.academic_goal import AcademicGoal
    from backend.models.revision import RevisionSchedule
    from backend.models.student import Student
    from backend.models.study_plan import StudyPlan, StudyPlanActivity
    from backend.models.subject import Subject, Topic

    db_path = tmp_path / "alembic_p4_iso.db"
    alembic_cfg = Config(str(Path(__file__).resolve().parent.parent / "alembic.ini"))
    alembic_cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_path}")
    command.upgrade(alembic_cfg, "0003_phase4")
    iso_sq = create_engine(f"sqlite:///{db_path}")
    try:
        assert "study_sessions" in set(inspect(iso_sq).get_table_names())
    finally:
        iso_sq.dispose()

    # Genuine isolated PostgreSQL schema test (never touches public data)
    settings = get_settings()
    schema_name = "_p4_iso_pytest"
    with engine.begin() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
        conn.execute(text(f"CREATE SCHEMA {schema_name}"))

    pg_iso = create_engine(
        settings.sqlalchemy_url,
        connect_args={"options": f"-c search_path={schema_name}"},
    )
    try:
        Base.metadata.create_all(bind=pg_iso)
        IsoSession = sessionmaker(bind=pg_iso, autoflush=False, autocommit=False)
        db = IsoSession()
        try:
            st = Student(
                full_name="PG Constraint Student",
                email="pgiso@example.com",
                hashed_password="hash_placeholder",
                academic_level="Undergraduate - Year 2",
                course_or_stream="CS",
                learning_preferences={},
            )
            subj = Subject(name="PG Subj", description="Desc")
            db.add_all([st, subj])
            db.flush()
            top = Topic(subject_id=subj.id, name="PG Topic", description="Desc")
            db.add(top)
            db.commit()

            # UNIQUE constraint on revision_schedules(student_id, topic_id)
            db.add(
                RevisionSchedule(
                    student_id=st.id,
                    subject_id=subj.id,
                    topic_id=top.id,
                    interval_step=0,
                    current_interval_days=1,
                    next_review_date=date.today(),
                    is_active=True,
                )
            )
            db.commit()

            with pytest.raises(IntegrityError):
                db.add(
                    RevisionSchedule(
                        student_id=st.id,
                        subject_id=subj.id,
                        topic_id=top.id,
                        interval_step=0,
                        current_interval_days=1,
                        next_review_date=date.today(),
                        is_active=True,
                    )
                )
                db.commit()
            db.rollback()

            # ForeignKey ON DELETE CASCADE from study_plans -> study_plan_activities
            plan = StudyPlan(
                student_id=st.id,
                title="PG Cascade Plan",
                plan_type="daily",
                start_date=date.today(),
                end_date=date.today(),
                planned_total_minutes=30,
                status="active",
                version=1,
            )
            db.add(plan)
            db.flush()
            db.add(
                StudyPlanActivity(
                    plan_id=plan.id,
                    student_id=st.id,
                    subject_id=subj.id,
                    topic_id=top.id,
                    scheduled_date=date.today(),
                    slot_order=1,
                    activity_type="concept_study",
                    title="Child Activity",
                    description="Verify FK cascade deletion.",
                    estimated_minutes=30,
                    priority_score=0.5,
                    priority_label="medium",
                    reason="Cascade check.",
                    status="pending",
                )
            )
            db.commit()
            plan_id = plan.id
            db.delete(plan)
            db.commit()
            assert db.query(StudyPlanActivity).filter(StudyPlanActivity.plan_id == plan_id).count() == 0

            # Valid goal passes cleanly
            db.add(
                AcademicGoal(
                    student_id=st.id,
                    title="PG Valid Goal",
                    category="improve_subject",
                    subject_id=subj.id,
                    target_minutes=300,
                    priority="medium",
                    status="active",
                )
            )
            db.commit()
        finally:
            db.close()
    finally:
        pg_iso.dispose()
        with engine.begin() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))



def test_postgresql_phase5_mentor_tables_and_checkin_persistence() -> None:
    """Verify Phase 5 mentor tables (35 total) in PostgreSQL and clean check-in cascade in isolated schema."""
    from sqlalchemy import create_engine, text
    from sqlalchemy.orm import sessionmaker
    from backend.database import Base
    from backend.models.mentor import StudentCheckIn
    from backend.models.student import Student

    tables = set(inspect(engine).get_table_names())
    assert {"student_checkins", "mentor_recommendations"}.issubset(tables)
    assert len(tables) >= 35

    settings = get_settings()
    schema_name = "_p5_iso_pytest"
    with engine.begin() as conn:
        conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
        conn.execute(text(f"CREATE SCHEMA {schema_name}"))

    pg_iso = create_engine(
        settings.sqlalchemy_url,
        connect_args={"options": f"-c search_path={schema_name}"},
    )
    try:
        Base.metadata.create_all(bind=pg_iso)
        IsoSession = sessionmaker(bind=pg_iso, autoflush=False, autocommit=False)
        db = IsoSession()
        try:
            st = Student(
                full_name="PG Mentor Student",
                email="pgmentor@example.com",
                hashed_password="hash_placeholder",
                academic_level="Undergraduate - Year 3",
                course_or_stream="CS",
                learning_preferences={},
            )
            db.add(st)
            db.flush()
            ci = StudentCheckIn(
                student_id=st.id,
                mood_state="confused",
                needs_simpler_explanation=True,
                energy_level=2,
            )
            db.add(ci)
            db.commit()
            assert db.query(StudentCheckIn).filter(StudentCheckIn.student_id == st.id).count() == 1
            db.delete(st)
            db.commit()
            assert db.query(StudentCheckIn).count() == 0
        finally:
            db.close()
    finally:
        pg_iso.dispose()
        with engine.begin() as conn:
            conn.execute(text(f"DROP SCHEMA IF EXISTS {schema_name} CASCADE"))
