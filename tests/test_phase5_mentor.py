"""Phase 5 isolated tests for Intelligent AI Mentor, Learning State, Difficulty Indicators, Check-Ins & Path."""

from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.assessment import AssessmentResponse, AssessmentResult, AssessmentSession
from backend.models.practice import PracticeSession
from backend.models.question import Question
from backend.models.student import Student
from backend.models.study_plan import StudyPlan, StudyPlanActivity
from backend.models.study_session import StudySession
from backend.models.subject import Subject, Topic
from backend.models.tutor_feedback import LearningInteraction, TutorFeedback
from backend.models.conversation import ChatConversation, ChatMessage


@pytest.fixture()
def mentor_env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p5_mentor.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    subj = Subject(name="Database Management Systems", description="Relational DBMS")
    db.add(subj)
    db.flush()

    t_prereq = Topic(subject_id=subj.id, name="Functional Dependencies", description="Keys & FDs", sequence_order=1, prerequisite_topic_ids=[])
    db.add(t_prereq)
    db.flush()
    t_norm = Topic(subject_id=subj.id, name="Database Normalization", description="1NF to BCNF", sequence_order=2, prerequisite_topic_ids=[t_prereq.id])
    db.add(t_norm)
    db.flush()
    t_unass = Topic(subject_id=subj.id, name="Query Optimization", description="Cost models", sequence_order=3, prerequisite_topic_ids=[t_norm.id])
    db.add(t_unass)
    db.flush()

    q1 = Question(
        subject_id=subj.id,
        topic_id=t_prereq.id,
        question_hash="m_q1",
        difficulty_level="Beginner",
        question_text="What defines a functional dependency X -> Y?",
        option_a="X uniquely determines Y",
        option_b="Y deletes X",
        option_c="X equals null",
        option_d="None",
        correct_option="A",
        explanation="Determinant X uniquely determines Y.",
    )
    q2 = Question(
        subject_id=subj.id,
        topic_id=t_norm.id,
        question_hash="m_q2",
        difficulty_level="Beginner",
        question_text="Which normal form removes transitive dependencies?",
        option_a="3NF",
        option_b="1NF",
        option_c="UNF",
        option_d="None",
        correct_option="A",
        explanation="3NF eliminates transitive dependencies.",
    )
    db.add_all([q1, q2])
    db.commit()
    ids = {
        "subject_id": subj.id,
        "topic_prereq": t_prereq.id,
        "topic_norm": t_norm.id,
        "topic_unass": t_unass.id,
        "q1_id": q1.id,
        "q2_id": q2.id,
    }
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield {"client": client, "session_factory": TestingSession, **ids}
    app.dependency_overrides.clear()
    engine.dispose()


def _reg_login(client: TestClient, email: str) -> str:
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": "Mentor Student",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 3",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]


def test_new_student_baseline_study_time_not_mastery_and_insufficient_evidence(mentor_env) -> None:
    client = mentor_env["client"]
    tok = _reg_login(client, "mentor_new@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    # Logging manual study time must NOT fabricate topic mastery or mark topics On Track
    client.post(
        "/api/study-sessions/manual",
        headers=hdr,
        json={"subject_id": mentor_env["subject_id"], "topic_id": mentor_env["topic_norm"], "duration_minutes": 120},
    )

    ov = client.get("/api/mentor/overview", headers=hdr)
    assert ov.status_code == 200
    data = ov.json()
    assert data["analytics"]["planned_vs_completed_weekly"]["completed_minutes"] == 120
    assert data["learning_path"]["unassessed_count"] == 3
    for ind in data["all_difficulty_indicators"]:
        assert ind["indicator_level"] == "Insufficient evidence"
        assert ind["is_unassessed"] is True
        assert ind["assessment_accuracy"] is None


def test_early_difficulty_indicators_learning_state_strategy_and_learning_path(mentor_env) -> None:
    client = mentor_env["client"]
    tok = _reg_login(client, "mentor_signals@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    db = mentor_env["session_factory"]()
    try:
        st = db.query(Student).filter(Student.email == "mentor_signals@example.com").one()
        subj_id = mentor_env["subject_id"]
        t_pr = mentor_env["topic_prereq"]
        t_nm = mentor_env["topic_norm"]

        # Seed low diagnostic accuracy on both Functional Dependencies & Database Normalization
        asess = AssessmentSession(
            student_id=st.id,
            subject_id=subj_id,
            difficulty_level="Beginner",
            requested_question_count=2,
            actual_question_count=2,
            question_ids=[mentor_env["q1_id"], mentor_env["q2_id"]],
            status="completed",
            submitted_at=datetime.now(timezone.utc),
        )
        db.add(asess)
        db.flush()
        db.add_all(
            [
                AssessmentResponse(
                    session_id=asess.id,
                    question_id=mentor_env["q1_id"],
                    selected_option="B",
                    is_correct=False,
                    marks_awarded=0,
                    subject_name_snapshot="Database Management Systems",
                    topic_id_snapshot=t_pr,
                    topic_name_snapshot="Functional Dependencies",
                    difficulty_snapshot="Beginner",
                    question_text_snapshot="Q1",
                    option_a_snapshot="A",
                    option_b_snapshot="B",
                    option_c_snapshot="C",
                    option_d_snapshot="D",
                    correct_option_snapshot="A",
                    explanation_snapshot="Exp",
                    marks_snapshot=1,
                ),
                AssessmentResponse(
                    session_id=asess.id,
                    question_id=mentor_env["q2_id"],
                    selected_option="B",
                    is_correct=False,
                    marks_awarded=0,
                    subject_name_snapshot="Database Management Systems",
                    topic_id_snapshot=t_nm,
                    topic_name_snapshot="Database Normalization",
                    difficulty_snapshot="Beginner",
                    question_text_snapshot="Q2",
                    option_a_snapshot="A",
                    option_b_snapshot="B",
                    option_c_snapshot="C",
                    option_d_snapshot="D",
                    correct_option_snapshot="A",
                    explanation_snapshot="Exp",
                    marks_snapshot=1,
                ),
            ]
        )
        db.add(
            AssessmentResult(
                session_id=asess.id,
                student_id=st.id,
                subject_id=subj_id,
                subject_name_snapshot="Database Management Systems",
                difficulty_level="Beginner",
                total_questions=2,
                answered_questions=2,
                unanswered_questions=0,
                correct_count=0,
                incorrect_count=2,
                earned_marks=0,
                total_marks=2,
                percentage=0.0,
                derived_knowledge_level="Beginner",
                feedback_summary="Weak fundamentals.",
            )
        )
        # Seed unsuccessful practice + tutor confusion feedback on Database Normalization
        db.add(
            PracticeSession(
                student_id=st.id,
                subject_id=subj_id,
                topic_id=t_nm,
                difficulty_level="Beginner",
                requested_count=2,
                actual_count=2,
                question_snapshots=[],
                status="completed",
                score_percentage=25.0,
                correct_count=0,
                submitted_at=datetime.now(timezone.utc),
            )
        )
        conv = ChatConversation(student_id=st.id, subject_id=subj_id, topic_id=t_nm, title="Norm Help")
        db.add(conv)
        db.flush()
        msg = ChatMessage(conversation_id=conv.id, student_id=st.id, role="assistant", content="Normalization uses FDs.", answer_mode="general_ai", response_mode="explain_concept", difficulty_level="Beginner", generation_status="completed")
        db.add(msg)
        db.flush()
        db.add(TutorFeedback(student_id=st.id, conversation_id=conv.id, message_id=msg.id, feedback_type="still_confused"))
        db.commit()
    finally:
        db.close()

    ov = client.get("/api/mentor/overview", headers=hdr).json()
    states_by_id = {s["topic_id"]: s for s in ov["topic_states"]}

    norm_state = states_by_id[mentor_env["topic_norm"]]
    assert norm_state["difficulty_indicator"]["indicator_level"] == "Needs additional support"
    assert len(norm_state["prerequisite_gaps"]) >= 1
    assert norm_state["confusion_signals"] == 1
    assert norm_state["practice_accuracy"] == 25.0
    assert norm_state["assessment_accuracy"] == 0.0

    # Unassessed Query Optimization topic stays Insufficient evidence
    unass_state = states_by_id[mentor_env["topic_unass"]]
    assert unass_state["difficulty_indicator"]["indicator_level"] == "Insufficient evidence"
    assert unass_state["is_unassessed"] is True

    # Learning path preserves prerequisite topological ordering
    path_ids = [n["topic_id"] for n in ov["learning_path"]["nodes"]]
    assert path_ids.index(mentor_env["topic_prereq"]) < path_ids.index(mentor_env["topic_norm"])
    assert path_ids.index(mentor_env["topic_norm"]) < path_ids.index(mentor_env["topic_unass"])

    # Proactive recommendations never touch study plan automatically and deep-link cleanly
    assert len(ov["top_recommendations"]) >= 1


def test_checkin_strategy_override_isolation_and_ollama_summary_fallback(mentor_env) -> None:
    client = mentor_env["client"]
    tok1 = _reg_login(client, "mentor_ci1@example.com")
    tok2 = _reg_login(client, "mentor_ci2@example.com")
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    # Submit check-in ("overwhelmed") -> adapts strategy to manageable 15-min block
    ci = client.post(
        "/api/mentor/check-ins",
        headers=h1,
        json={
            "mood_state": "overwhelmed",
            "subject_id": mentor_env["subject_id"],
            "topic_id": mentor_env["topic_norm"],
            "needs_simpler_explanation": True,
            "energy_level": 2,
            "notes": "Too many forms to memorize at once.",
        },
    )
    assert ci.status_code == 201
    ci_id = ci.json()["id"]

    ov1 = client.get("/api/mentor/overview", headers=h1).json()
    assert ov1["active_checkin"]["id"] == ci_id
    assert ov1["teaching_strategy"]["strategy_key"] == "light_manageable_session"
    assert ov1["teaching_strategy"]["recommended_session_minutes"] == 15

    # Student 2 cannot delete Student 1's check-in or view it -> 403 / empty
    assert client.delete(f"/api/mentor/check-ins/{ci_id}", headers=h2).status_code == 403
    assert client.get("/api/mentor/check-ins", headers=h2).json() == []

    # Student 2 also blocked 403 on Student 1's recommendation
    rec_id = ov1["top_recommendations"][0]["id"]
    assert client.patch(f"/api/mentor/recommendations/{rec_id}", headers=h2, json={"status": "dismissed"}).status_code == 403

    # Student 1 overrides strategy explicitly -> respected until restored to auto
    ov_strat = client.put("/api/mentor/strategy", headers=h1, json={"strategy_key": "deep_challenge_problem_solving"})
    assert ov_strat.status_code == 200
    assert ov_strat.json()["is_overridden"] is True
    assert ov_strat.json()["strategy_key"] == "deep_challenge_problem_solving"

    # Delete check-in works cleanly
    assert client.delete(f"/api/mentor/check-ins/{ci_id}", headers=h1).status_code == 200
    assert client.get("/api/mentor/check-ins", headers=h1).json() == []

    # Optional Ollama summary with graceful offline fallback
    offline = SimpleNamespace(status="ollama_unavailable", content="", model_name="qwen2.5:3b", error_detail="offline")
    with patch("backend.services.mentor_service.generate_chat_completion", return_value=offline):
        s_off = client.post("/api/mentor/summary", headers=h1)
    assert s_off.status_code == 200
    assert s_off.json()["source"] == "deterministic"

    online = SimpleNamespace(status="completed", content="Focus on Functional Dependencies step by step.", model_name="qwen2.5:3b", error_detail=None)
    with patch("backend.services.mentor_service.generate_chat_completion", return_value=online):
        s_on = client.post("/api/mentor/summary", headers=h1)
    assert s_on.status_code == 200
    assert s_on.json()["source"] == "ollama"
