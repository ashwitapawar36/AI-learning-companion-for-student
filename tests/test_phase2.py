"""Isolated backend, Alembic migration, assessment, analytics, and security tests for Phase 2."""

from collections.abc import Generator
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import threading

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.orm import Session, sessionmaker

from backend.config import BASE_DIR, get_settings
from backend.database import Base, get_db
from backend.main import app
from backend.models.question import Question
from backend.models.recommendation import LearningRecommendation
from backend.services.adaptive_learning_service import (
    classify_knowledge_level,
    recommend_difficulty_for_performance,
)
from backend.services.demo_question_bank import validate_demo_question_bank
from backend.services.subject_service import seed_demonstration_data

TEST_JWT_SECRET = "test-only-phase2-jwt-secret-key-with-more-than-32-chars"


@pytest.fixture()
def phase2_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Provide an isolated SQLite DB seeded with demo subjects/topics/questions."""
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
    monkeypatch.setenv("ENABLE_OLLAMA_FEEDBACK", "false")
    get_settings.cache_clear()

    db_file = tmp_path / "phase2_test.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )
    Base.metadata.create_all(bind=test_engine)

    with TestingSessionLocal() as db:
        seed_demonstration_data(db)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        yield client, TestingSessionLocal
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        get_settings.cache_clear()


def _register_and_auth_headers(
    client: TestClient,
    email: str = "student2@example.edu",
    full_name: str = "Student Two",
) -> tuple[dict[str, str], dict]:
    resp = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": "StrongPass123",
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    return {"Authorization": f"Bearer {data['access_token']}"}, data["student"]


def test_alembic_migrations_support_fresh_and_phase1_databases(tmp_path: Path) -> None:
    """Alembic upgrades both a fresh DB and a simulated Phase 1 DB without data loss."""
    # 1. Fresh empty DB
    fresh_db = tmp_path / "fresh_alembic.db"
    cfg_fresh = Config(str(BASE_DIR / "alembic.ini"))
    cfg_fresh.set_main_option("sqlalchemy.url", f"sqlite:///{fresh_db}")
    command.upgrade(cfg_fresh, "head")

    fresh_eng = create_engine(f"sqlite:///{fresh_db}")
    fresh_tables = set(inspect(fresh_eng).get_table_names())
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
    }.issubset(fresh_tables)
    fresh_eng.dispose()

    # 2. Existing Phase 1 DB with a student record preserved
    p1_db = tmp_path / "phase1_existing.db"
    p1_eng = create_engine(f"sqlite:///{p1_db}")
    with p1_eng.begin() as conn:
        conn.execute(text("""
            CREATE TABLE students (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name VARCHAR(150) NOT NULL,
                email VARCHAR(255) NOT NULL UNIQUE,
                hashed_password VARCHAR(255) NOT NULL,
                academic_level VARCHAR(80) NOT NULL,
                course_or_stream VARCHAR(120) NOT NULL DEFAULT '',
                learning_preferences JSON NOT NULL,
                account_status VARCHAR(32) NOT NULL DEFAULT 'active',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE student_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_id INTEGER NOT NULL UNIQUE REFERENCES students(id) ON DELETE CASCADE,
                bio TEXT,
                preferred_learning_style VARCHAR(60) NOT NULL DEFAULT 'Step-by-Step',
                preferred_explanation_difficulty VARCHAR(40) NOT NULL DEFAULT 'intermediate',
                daily_study_goal INTEGER NOT NULL DEFAULT 60,
                areas_of_interest JSON NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL
            )
        """))
        conn.execute(text("""
            CREATE TABLE revoked_tokens (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                jti VARCHAR(64) NOT NULL UNIQUE,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                expires_at DATETIME NOT NULL,
                revoked_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL
            )
        """))
        conn.execute(text("""
            INSERT INTO students (full_name, email, hashed_password, academic_level, course_or_stream, learning_preferences)
            VALUES ('Legacy Student', 'legacy@example.edu', '$argon2id$hash', 'Undergraduate - Year 1', 'CS', '{}')
        """))
        conn.execute(text("""
            INSERT INTO student_profiles (student_id, areas_of_interest)
            VALUES (1, '["Python"]')
        """))
    p1_eng.dispose()

    cfg_p1 = Config(str(BASE_DIR / "alembic.ini"))
    cfg_p1.set_main_option("sqlalchemy.url", f"sqlite:///{p1_db}")
    command.upgrade(cfg_p1, "head")

    upgraded_eng = create_engine(f"sqlite:///{p1_db}")
    insp = inspect(upgraded_eng)
    profile_cols = {c["name"] for c in insp.get_columns("student_profiles")}
    assert {
        "subjects_studied",
        "learning_objectives",
        "preferred_learning_language",
        "self_assessed_knowledge_level",
        "difficult_subjects",
        "difficult_topics",
        "preferred_learning_pace",
        "academic_goals",
    }.issubset(profile_cols)
    with upgraded_eng.connect() as conn:
        email = conn.execute(text("SELECT email FROM students WHERE id = 1")).scalar_one()
        assert email == "legacy@example.edu"
    upgraded_eng.dispose()


def test_question_bank_validation_and_idempotent_seeding(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Demo question bank has >= 225 valid questions and re-seeding adds 0 duplicates."""
    _, session_factory = phase2_env
    stats = validate_demo_question_bank()
    assert stats["subjects"] == 5
    assert stats["topics"] == 15
    assert stats["questions"] >= 225

    with session_factory() as db:
        reseed = seed_demonstration_data(db)
        assert reseed["subjects_created"] == 0
        assert reseed["topics_created"] == 0
        assert reseed["questions_created"] == 0
        assert reseed["total_questions"] == stats["questions"]


def test_learning_profile_update_and_completion_percentage(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Learning profile retrieval/update persists and updates completion percentage."""
    client, _ = phase2_env
    headers, _ = _register_and_auth_headers(client, email="lp@example.edu")

    initial = client.get("/api/learning/profile", headers=headers)
    assert initial.status_code == 200
    initial_pct = initial.json()["profile_completion_percentage"]
    assert 0 < initial_pct < 100

    updated = client.put(
        "/api/learning/profile",
        headers=headers,
        json={
            "bio": "CS undergrad focused on Python and DBMS.",
            "areas_of_interest": ["Python", "SQL"],
            "subjects_studied": ["Python Programming", "Database Management Systems"],
            "learning_objectives": "Master SQL joins and recursion.",
            "preferred_learning_language": "English",
            "self_assessed_knowledge_level": "Intermediate",
            "difficult_subjects": ["Mathematics"],
            "difficult_topics": ["Normalization, Transactions, and Indexing"],
            "preferred_learning_pace": "slow",
            "academic_goals": "Score above 85% in final exams.",
            "daily_study_goal": 90,
        },
    )
    assert updated.status_code == 200
    body = updated.json()
    assert body["profile_completion_percentage"] == 100
    assert body["preferred_learning_pace"] == "slow"
    assert body["self_assessed_knowledge_level"] == "Intermediate"
    assert body["subjects_studied"] == ["Python Programming", "Database Management Systems"]


def test_subjects_and_topics_retrieval(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Subjects and topics endpoints return seeded curriculum with difficulty counts."""
    client, _ = phase2_env
    headers, _ = _register_and_auth_headers(client, email="subj@example.edu")

    subj_resp = client.get("/api/subjects", headers=headers)
    assert subj_resp.status_code == 200
    subjects = subj_resp.json()
    assert len(subjects) == 5
    names = {s["name"] for s in subjects}
    assert {
        "Python Programming",
        "Database Management Systems",
        "Mathematics",
        "Computer Networks",
        "Artificial Intelligence",
    } == names

    first_id = subjects[0]["id"]
    topics_resp = client.get(f"/api/subjects/{first_id}/topics", headers=headers)
    assert topics_resp.status_code == 200
    topics = topics_resp.json()["topics"]
    assert len(topics) >= 3
    for t in topics:
        assert t["question_counts"]["Beginner"] >= 5
        assert t["question_counts"]["Intermediate"] >= 5
        assert t["question_counts"]["Advanced"] >= 5


def test_assessment_lifecycle_scoring_unanswered_and_snapshot_preservation(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Assessment starts without leaking answers, evaluates accurately, handles unanswered, and preserves snapshots."""
    client, session_factory = phase2_env
    headers, _ = _register_and_auth_headers(client, email="assess@example.edu")

    subjects = client.get("/api/subjects", headers=headers).json()
    py_subj = next(s for s in subjects if s["name"] == "Python Programming")
    topics = client.get(f"/api/subjects/{py_subj['id']}/topics", headers=headers).json()["topics"]
    first_topic = topics[0]

    # Request more questions than available in a single topic+difficulty (5 available, request 8)
    start_resp = client.post(
        "/api/assessments/start",
        headers=headers,
        json={
            "subject_id": py_subj["id"],
            "topic_id": first_topic["id"],
            "difficulty_level": "Beginner",
            "question_count": 8,
        },
    )
    assert start_resp.status_code == 201
    session_data = start_resp.json()
    aid = session_data["assessment_id"]
    assert session_data["actual_question_count"] == 5
    assert session_data["notice"] is not None
    questions = session_data["questions"]
    assert len({q["id"] for q in questions}) == 5

    # Ensure no answer leakage in start or GET session
    for q in questions:
        assert "correct_option" not in q
        assert "explanation" not in q
    get_resp = client.get(f"/api/assessments/{aid}", headers=headers)
    assert get_resp.status_code == 200
    for q in get_resp.json()["questions"]:
        assert "correct_option" not in q
        assert "explanation" not in q

    # Cannot inspect results before submitting
    assert client.get(f"/api/assessments/{aid}/results", headers=headers).status_code == 400

    # Invalid question ID rejected
    bad_q = client.post(
        f"/api/assessments/{aid}/submit",
        headers=headers,
        json={"answers": [{"question_id": 999999, "selected_option": "A"}]},
    )
    assert bad_q.status_code == 400

    # Lookup real answer keys directly in DB for deterministic assertion (3 correct, 1 wrong, 1 unanswered)
    with session_factory() as db:
        q_rows = {
            q.id: q.correct_option
            for q in db.scalars(select(Question).where(Question.id.in_([q["id"] for q in questions])))
        }

    wrong_map = {"A": "B", "B": "C", "C": "D", "D": "A"}
    submit_answers = [
        {"question_id": questions[0]["id"], "selected_option": q_rows[questions[0]["id"]]},
        {"question_id": questions[1]["id"], "selected_option": q_rows[questions[1]["id"]]},
        {"question_id": questions[2]["id"], "selected_option": q_rows[questions[2]["id"]]},
        {"question_id": questions[3]["id"], "selected_option": wrong_map[q_rows[questions[3]["id"]]]},
        {"question_id": questions[4]["id"], "selected_option": None},
    ]

    submit_resp = client.post(
        f"/api/assessments/{aid}/submit",
        headers=headers,
        json={"answers": submit_answers},
    )
    assert submit_resp.status_code == 200
    result = submit_resp.json()
    assert result["total_questions"] == 5
    assert result["answered_questions"] == 4
    assert result["unanswered_questions"] == 1
    assert result["correct_count"] == 3
    assert result["incorrect_count"] == 2
    assert result["percentage"] == 60.0
    assert result["derived_knowledge_level"] == "Intermediate"
    assert result["feedback_source"] == "deterministic"

    # Duplicate submission blocked with 409 Conflict
    dup_resp = client.post(
        f"/api/assessments/{aid}/submit",
        headers=headers,
        json={"answers": submit_answers},
    )
    assert dup_resp.status_code == 409

    # Mutate underlying question in DB and verify historical result remains unchanged!
    orig_q_text = questions[0]["question_text"]
    with session_factory() as db:
        q0 = db.scalar(select(Question).where(Question.id == questions[0]["id"]))
        assert q0 is not None
        q0.question_text = "MODIFIED QUESTION TEXT IN BANK"
        q0.correct_option = wrong_map[q0.correct_option]
        db.add(q0)
        db.commit()

    preserved = client.get(f"/api/assessments/{aid}/results", headers=headers)
    assert preserved.status_code == 200
    p_data = preserved.json()
    assert p_data["percentage"] == 60.0
    assert p_data["question_reviews"][0]["question_text"] == orig_q_text
    assert p_data["question_reviews"][0]["is_correct"] is True

    # Assessment history returns the completed attempt
    hist = client.get("/api/assessments/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()) == 1
    assert hist.json()[0]["assessment_id"] == aid
    assert hist.json()[0]["percentage"] == 60.0


def test_concurrent_assessment_submission_conflict(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Simultaneous submissions on the same session allow only one success and reject duplicates."""
    client, _ = phase2_env
    headers, _ = _register_and_auth_headers(client, email="concurrent@example.edu")
    subjects = client.get("/api/subjects", headers=headers).json()

    start_resp = client.post(
        "/api/assessments/start",
        headers=headers,
        json={"subject_id": subjects[0]["id"], "difficulty_level": "Beginner", "question_count": 3},
    )
    assert start_resp.status_code == 201
    sess = start_resp.json()
    aid = sess["assessment_id"]
    answers = [{"question_id": q["id"], "selected_option": "A"} for q in sess["questions"]]

    barrier = threading.Barrier(2)

    def _submit() -> int:
        barrier.wait()
        return client.post(
            f"/api/assessments/{aid}/submit",
            headers=headers,
            json={"answers": answers},
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        statuses = sorted(list(pool.map(lambda _: _submit(), range(2))))

    assert statuses == [200, 409]


def test_knowledge_classification_empty_state_and_recommendations(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Knowledge classification, empty analytics, unassessed topics, and deduplicated recommendations work."""
    assert classify_knowledge_level(0.0) == "Beginner"
    assert classify_knowledge_level(39.0) == "Beginner"
    assert classify_knowledge_level(40.0) == "Intermediate"
    assert classify_knowledge_level(69.0) == "Intermediate"
    assert classify_knowledge_level(70.0) == "Proficient"
    assert classify_knowledge_level(89.0) == "Proficient"
    assert classify_knowledge_level(90.0) == "Advanced"
    assert recommend_difficulty_for_performance(30.0, "Beginner", "moderate") == "Beginner"
    assert recommend_difficulty_for_performance(55.0, "Beginner", "moderate") == "Intermediate"
    assert recommend_difficulty_for_performance(95.0, "Beginner", "fast") == "Advanced"

    client, session_factory = phase2_env
    headers, student = _register_and_auth_headers(client, email="analytics@example.edu")

    # Empty state before any assessments
    empty_perf = client.get("/api/learning/performance", headers=headers)
    assert empty_perf.status_code == 200
    ep = empty_perf.json()
    assert ep["has_assessments"] is False
    assert ep["assessment_derived_knowledge_level"] is None
    assert ep["weak_topics"] == []
    assert ep["unassessed_topics_count"] == 15
    assert ep["evidence_status"] == "Insufficient"

    # Initial recommendations without assessment history
    rec0 = client.get("/api/learning/recommendations", headers=headers)
    assert rec0.status_code == 200
    assert rec0.json()["recommended_difficulty"] == "Beginner"
    assert any(r["category"] == "next_assessment" for r in rec0.json()["recommendations"])

    # Take an assessment and intentionally score 0% to verify Weak topic classification & Ollama fallback
    subjects = client.get("/api/subjects", headers=headers).json()
    dbms = next(s for s in subjects if s["name"] == "Database Management Systems")
    topics = client.get(f"/api/subjects/{dbms['id']}/topics", headers=headers).json()["topics"]
    target_topic = topics[0]

    start = client.post(
        "/api/assessments/start",
        headers=headers,
        json={
            "subject_id": dbms["id"],
            "topic_id": target_topic["id"],
            "difficulty_level": "Beginner",
            "question_count": 5,
        },
    ).json()

    wrong_map = {"A": "B", "B": "C", "C": "D", "D": "A"}
    with session_factory() as db:
        q_rows = {
            q.id: q.correct_option
            for q in db.scalars(select(Question).where(Question.id.in_([q["id"] for q in start["questions"]])))
        }

    wrong_answers = [
        {"question_id": q["id"], "selected_option": wrong_map[q_rows[q["id"]]]}
        for q in start["questions"]
    ]
    submit = client.post(
        f"/api/assessments/{start['assessment_id']}/submit",
        headers=headers,
        json={"answers": wrong_answers},
    )
    assert submit.status_code == 200
    assert submit.json()["percentage"] == 0.0
    assert submit.json()["derived_knowledge_level"] == "Beginner"

    perf = client.get("/api/learning/performance", headers=headers).json()
    assert perf["has_assessments"] is True
    assert perf["total_assessments_completed"] == 1
    assert perf["assessment_derived_knowledge_level"] == "Beginner"
    assert perf["evidence_status"] == "Provisional"
    assert target_topic["name"] in perf["weak_topics"]
    # Unassessed 14 topics must NOT be marked weak
    assert perf["unassessed_topics_count"] == 14
    assert len(perf["topic_performance"]) == 1

    # Subject and topic performance sub-endpoints
    assert len(client.get("/api/learning/performance/subjects", headers=headers).json()) == 1
    assert len(client.get("/api/learning/performance/topics", headers=headers).json()) == 1

    # Recommendations refresh without leaving duplicate rows in DB
    r1 = client.get("/api/learning/recommendations", headers=headers).json()
    r2 = client.get("/api/learning/recommendations", headers=headers).json()
    assert len(r1["recommendations"]) == len(r2["recommendations"])
    assert any(r["category"] == "topic_to_revise" for r in r2["recommendations"])
    with session_factory() as db:
        db_recs = list(
            db.scalars(
                select(LearningRecommendation).where(
                    LearningRecommendation.student_id == student["id"]
                )
            )
        )
        assert len(db_recs) == len(r2["recommendations"])


def test_ollama_unavailable_fallback_during_submission(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When Ollama is enabled but unreachable, submission still succeeds with deterministic feedback."""
    monkeypatch.setenv("ENABLE_OLLAMA_FEEDBACK", "true")
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:59999")
    monkeypatch.setenv("OLLAMA_FEEDBACK_TIMEOUT_SECONDS", "0.5")
    get_settings.cache_clear()

    client, _ = phase2_env
    headers, _ = _register_and_auth_headers(client, email="ollama_down@example.edu")
    subjects = client.get("/api/subjects", headers=headers).json()
    start = client.post(
        "/api/assessments/start",
        headers=headers,
        json={"subject_id": subjects[0]["id"], "difficulty_level": "Beginner", "question_count": 2},
    ).json()

    resp = client.post(
        f"/api/assessments/{start['assessment_id']}/submit",
        headers=headers,
        json={"answers": [{"question_id": q["id"], "selected_option": "A"} for q in start["questions"]]},
    )
    assert resp.status_code == 200
    assert resp.json()["feedback_source"] == "deterministic"


def test_phase2_security_isolation_and_revoked_token(
    phase2_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Unauthorized, revoked JWT, and cross-student assessment access attempts are rejected."""
    client, _ = phase2_env

    # Missing JWT
    assert client.get("/api/subjects").status_code == 401
    assert client.get("/api/learning/profile").status_code == 401
    assert client.get("/api/learning/performance").status_code == 401
    assert client.get("/api/learning/recommendations").status_code == 401
    assert client.post("/api/assessments/start", json={"subject_id": 1}).status_code == 401

    headers_a, _ = _register_and_auth_headers(client, email="alice2@example.edu")
    headers_b, _ = _register_and_auth_headers(client, email="bob2@example.edu")

    subjects = client.get("/api/subjects", headers=headers_a).json()
    start_a = client.post(
        "/api/assessments/start",
        headers=headers_a,
        json={"subject_id": subjects[0]["id"], "difficulty_level": "Beginner", "question_count": 2},
    ).json()
    aid = start_a["assessment_id"]

    # Student B cannot view or submit Student A's assessment
    assert client.get(f"/api/assessments/{aid}", headers=headers_b).status_code == 403
    assert (
        client.post(
            f"/api/assessments/{aid}/submit",
            headers=headers_b,
            json={"answers": [{"question_id": q["id"], "selected_option": "A"} for q in start_a["questions"]]},
        ).status_code
        == 403
    )
    assert client.get(f"/api/assessments/{aid}/results", headers=headers_b).status_code == 403

    # Revoked token rejected across Phase 2 endpoints
    assert client.post("/api/auth/logout", headers=headers_a).status_code == 200
    assert client.get("/api/learning/profile", headers=headers_a).status_code == 401
    assert client.get("/api/learning/performance", headers=headers_a).status_code == 401
    assert client.get(f"/api/assessments/{aid}", headers=headers_a).status_code == 401
