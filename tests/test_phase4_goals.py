"""Phase 4 isolated tests for Academic Goals, category-specific progress, and ownership."""

from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.assessment import AssessmentResponse, AssessmentResult, AssessmentSession
from backend.models.question import Question
from backend.models.student import Student
from backend.models.study_session import StudySession
from backend.models.subject import Subject, Topic


@pytest.fixture()
def goals_env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p4_goals.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    subj = Subject(name="Python Programming", description="Core Python")
    db.add(subj)
    db.flush()
    top = Topic(subject_id=subj.id, name="Decorators", description="Function wrappers")
    db.add(top)
    db.commit()
    subj_id, top_id = subj.id, top.id
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield {"client": client, "session_factory": TestingSession, "subject_id": subj_id, "topic_id": top_id}
    app.dependency_overrides.clear()
    engine.dispose()


def _reg_login(client: TestClient, email: str) -> str:
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": "Goal Student",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]


def test_goal_crud_validation_and_category_progress(goals_env) -> None:
    client = goals_env["client"]
    tok = _reg_login(client, "goal1@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    # Reject past target_date
    bad_date = client.post(
        "/api/goals",
        headers=hdr,
        json={
            "title": "Past Goal",
            "category": "improve_score",
            "subject_id": goals_env["subject_id"],
            "target_date": (date.today() - timedelta(days=2)).isoformat(),
        },
    )
    assert bad_date.status_code == 422

    # Create assessment score goal -> initially 0% (no fabricated mastery even if study time logged!)
    g_score = client.post(
        "/api/goals",
        headers=hdr,
        json={
            "title": "Reach 80% in Python Decorators",
            "category": "improve_score",
            "subject_id": goals_env["subject_id"],
            "topic_id": goals_env["topic_id"],
            "target_date": (date.today() + timedelta(days=10)).isoformat(),
            "target_score": 80.0,
            "priority": "high",
        },
    )
    assert g_score.status_code == 201
    gs = g_score.json()
    assert gs["progress_percentage"] == 0.0
    assert "No completed diagnostic assessments" in (gs["progress_explanation"] or "")

    # Create duration-tracked goal and confirm completed StudySession contributes strictly to duration goal
    g_time = client.post(
        "/api/goals",
        headers=hdr,
        json={
            "title": "Study Python 100 minutes",
            "category": "complete_topic",
            "subject_id": goals_env["subject_id"],
            "target_minutes": 100,
            "priority": "medium",
        },
    )
    assert g_time.status_code == 201
    gt_id = g_time.json()["id"]

    # Seed confirmed 40-min study session + 40% assessment accuracy (50% of 80% target)
    db = goals_env["session_factory"]()
    try:
        stu = db.query(Student).filter(Student.email == "goal1@example.com").first()
        db.add(
            StudySession(
                student_id=stu.id,
                subject_id=goals_env["subject_id"],
                entry_mode="manual",
                status="completed",
                started_at=datetime.now(timezone.utc) - timedelta(minutes=40),
                ended_at=datetime.now(timezone.utc),
                accumulated_seconds=2400,
                duration_minutes=40,
                was_confirmed=True,
            )
        )
        q = Question(
            subject_id=goals_env["subject_id"],
            topic_id=goals_env["topic_id"],
            question_hash="goal_q_hash_1",
            question_text="What wraps a function?",
            option_a="Decorator",
            option_b="Loop",
            option_c="Int",
            option_d="Str",
            correct_option="A",
            explanation="Decorators wrap callables.",
            difficulty_level="Beginner",
        )
        db.add(q)
        db.flush()
        sess = AssessmentSession(
            student_id=stu.id,
            subject_id=goals_env["subject_id"],
            topic_id=goals_env["topic_id"],
            difficulty_level="Beginner",
            requested_question_count=1,
            actual_question_count=1,
            question_ids=[q.id],
            status="completed",
            submitted_at=datetime.now(timezone.utc),
        )
        db.add(sess)
        db.flush()
        db.add(
            AssessmentResponse(
                session_id=sess.id,
                question_id=q.id,
                selected_option="A",
                is_correct=True,
                marks_awarded=1,
                subject_name_snapshot="Python Programming",
                topic_id_snapshot=goals_env["topic_id"],
                topic_name_snapshot="Decorators",
                difficulty_snapshot="Beginner",
                question_text_snapshot=q.question_text,
                option_a_snapshot=q.option_a,
                option_b_snapshot=q.option_b,
                option_c_snapshot=q.option_c,
                option_d_snapshot=q.option_d,
                correct_option_snapshot="A",
                explanation_snapshot=q.explanation,
            )
        )
        db.add(
            AssessmentResult(
                session_id=sess.id,
                student_id=stu.id,
                subject_id=goals_env["subject_id"],
                topic_id=goals_env["topic_id"],
                subject_name_snapshot="Python Programming",
                topic_name_snapshot="Decorators",
                difficulty_level="Beginner",
                total_questions=1,
                answered_questions=1,
                unanswered_questions=0,
                correct_count=1,
                incorrect_count=0,
                earned_marks=1,
                total_marks=1,
                percentage=100.0,
                derived_knowledge_level="Advanced",
                feedback_summary="100%",
            )
        )
        db.commit()
    finally:
        db.close()

    score_get = client.get(f"/api/goals/{gs['id']}", headers=hdr).json()
    assert score_get["progress_percentage"] == 100.0
    time_get = client.get(f"/api/goals/{gt_id}", headers=hdr).json()
    assert time_get["progress_percentage"] == 40.0

    # Pause, manual complete, delete
    paused = client.patch(f"/api/goals/{gt_id}", headers=hdr, json={"status": "paused"}).json()
    assert paused["status"] == "paused"
    done = client.patch(f"/api/goals/{gt_id}", headers=hdr, json={"status": "completed", "manual_completed": True}).json()
    assert done["progress_percentage"] == 100.0 and done["progress_source"] == "manual_completed"
    assert client.delete(f"/api/goals/{gt_id}", headers=hdr).status_code == 200
    assert client.get(f"/api/goals/{gt_id}", headers=hdr).status_code == 404


def test_goal_cross_student_isolation(goals_env) -> None:
    client = goals_env["client"]
    tok_a = _reg_login(client, "ga@example.com")
    tok_b = _reg_login(client, "gb@example.com")
    g = client.post(
        "/api/goals",
        headers={"Authorization": f"Bearer {tok_a}"},
        json={"title": "A's Goal", "category": "improve_subject", "subject_id": goals_env["subject_id"]},
    ).json()
    assert client.get(f"/api/goals/{g['id']}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 403
    assert client.patch(f"/api/goals/{g['id']}", headers={"Authorization": f"Bearer {tok_b}"}, json={"status": "paused"}).status_code == 403
    assert client.delete(f"/api/goals/{g['id']}", headers={"Authorization": f"Bearer {tok_b}"}).status_code == 403
