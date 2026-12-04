"""Phase 4 isolated tests for Learning Resources, Recommendations, and Document-Deletion Scrubbing."""

from datetime import datetime, timezone
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.assessment import AssessmentResponse, AssessmentResult, AssessmentSession
from backend.models.document import Document
from backend.models.document_chunk import DocumentChunk
from backend.models.learning_resource import LearningResource, ResourceRecommendation
from backend.models.practice import PracticeQuestion
from backend.models.question import Question
from backend.models.student import Student
from backend.models.study_plan import StudyPlan, StudyPlanActivity
from backend.models.subject import Subject, Topic


@pytest.fixture()
def res_env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p4_resources.db'}",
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
    db.flush()

    curated = LearningResource(
        subject_id=subj.id,
        topic_id=top.id,
        created_by_student_id=None,
        title="Official Python functools.wraps Guide",
        description="Official documentation on function decorators and wraps.",
        resource_type="official_docs",
        difficulty_level="Beginner",
        estimated_minutes=20,
        source_type="curated_verified",
        source_url="https://docs.python.org/3/library/functools.html",
        verification_status="verified",
        is_active=True,
    )
    adv_curated = LearningResource(
        subject_id=subj.id,
        topic_id=top.id,
        created_by_student_id=None,
        title="PEP 318 Function Decorators",
        description="Advanced specification for decorator syntax.",
        resource_type="official_docs",
        difficulty_level="Advanced",
        estimated_minutes=30,
        source_type="curated_verified",
        source_url="https://peps.python.org/pep-0318/",
        verification_status="verified",
        is_active=True,
    )
    db.add_all([curated, adv_curated])
    db.commit()
    ids = {"subject_id": subj.id, "topic_id": top.id, "curated_id": curated.id}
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
            "full_name": "Resource Student",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]


def test_browse_filter_url_validation_save_complete_and_isolation(res_env) -> None:
    client = res_env["client"]
    tok1 = _reg_login(client, "res1@example.com")
    tok2 = _reg_login(client, "res2@example.com")
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    # Filter curated catalog
    filt = client.get(
        "/api/resources",
        headers=h1,
        params={"subject_id": res_env["subject_id"], "difficulty": "Beginner", "search": "functools"},
    )
    assert filt.status_code == 200
    assert filt.json()["total_count"] == 1
    assert filt.json()["resources"][0]["title"] == "Official Python functools.wraps Guide"

    # Reject unsafe URL schemes
    for bad_url in ["javascript:alert(1)", "file:///etc/passwd", "ftp://example.com/a"]:
        bad = client.post(
            "/api/resources",
            headers=h1,
            json={
                "subject_id": res_env["subject_id"],
                "topic_id": res_env["topic_id"],
                "title": "Unsafe Resource",
                "description": "Should fail strict URL scheme validation.",
                "source_url": bad_url,
            },
        )
        assert bad.status_code == 422

    # Valid custom resource is labeled student_custom + unverified and private to creator
    good = client.post(
        "/api/resources",
        headers=h1,
        json={
            "subject_id": res_env["subject_id"],
            "topic_id": res_env["topic_id"],
            "title": "My Custom Decorator Blog",
            "description": "Helpful decorator walkthrough I found.",
            "resource_type": "article",
            "difficulty_level": "Intermediate",
            "estimated_minutes": 15,
            "source_url": "https://example.org/decorators",
        },
    )
    assert good.status_code == 201
    custom_data = good.json()
    assert custom_data["source_type"] == "student_custom"
    assert custom_data["verification_status"] == "unverified"
    custom_id = custom_data["id"]

    # Student 2 cannot inspect or bookmark Student 1's private custom resource
    assert client.get(f"/api/resources/{custom_id}", headers=h2).status_code == 403
    assert client.post(f"/api/resources/{custom_id}/save", headers=h2).status_code == 403

    # Save -> appears in /saved -> Complete -> Unsave
    cid = res_env["curated_id"]
    sv = client.post(f"/api/resources/{cid}/save", headers=h1)
    assert sv.status_code == 200 and sv.json()["is_saved"] is True

    saved_list = client.get("/api/resources/saved", headers=h1).json()
    saved_ids = {r["id"] for r in saved_list["resources"]}
    assert cid in saved_ids and custom_id in saved_ids

    comp = client.post(f"/api/resources/{cid}/complete", headers=h1)
    assert comp.status_code == 200 and comp.json()["is_completed"] is True

    unsv = client.delete(f"/api/resources/{cid}/save", headers=h1)
    assert unsv.status_code == 200 and unsv.json()["is_saved"] is False
    saved_after = client.get("/api/resources/saved", headers=h1).json()
    assert cid not in {r["id"] for r in saved_after["resources"]}


def test_rag_recommendations_and_document_deletion_scrubbing(res_env, tmp_path: Path) -> None:
    client = res_env["client"]
    tok1 = _reg_login(client, "ragres@example.com")
    h1 = {"Authorization": f"Bearer {tok1}"}

    SessionLocal = res_env["session_factory"]
    db = SessionLocal()
    student = db.query(Student).filter(Student.email == "ragres@example.com").one()
    subj_id = res_env["subject_id"]
    top_id = res_env["topic_id"]

    # Seed weak assessment result for Decorators
    q_bank = Question(
        subject_id=subj_id,
        topic_id=top_id,
        question_hash="res_q1",
        difficulty_level="Beginner",
        question_text="What syntax applies a decorator?",
        option_a="@dec",
        option_b="#dec",
        option_c="$dec",
        option_d="%dec",
        correct_option="A",
        explanation="Uses @.",
    )
    db.add(q_bank)
    db.flush()

    asess = AssessmentSession(
        student_id=student.id,
        subject_id=subj_id,
        topic_id=top_id,
        difficulty_level="Beginner",
        requested_question_count=1,
        actual_question_count=1,
        question_ids=[q_bank.id],
        status="completed",
        submitted_at=datetime.now(timezone.utc),
    )
    db.add(asess)
    db.flush()
    db.add(
        AssessmentResponse(
            session_id=asess.id,
            question_id=q_bank.id,
            selected_option="B",
            is_correct=False,
            marks_awarded=0,
            subject_name_snapshot="Python Programming",
            topic_id_snapshot=top_id,
            topic_name_snapshot="Decorators",
            difficulty_snapshot="Beginner",
            question_text_snapshot=q_bank.question_text,
            option_a_snapshot="@dec",
            option_b_snapshot="#dec",
            option_c_snapshot="$dec",
            option_d_snapshot="%dec",
            correct_option_snapshot="A",
            explanation_snapshot="Uses @.",
            marks_snapshot=1,
        )
    )
    db.add(
        AssessmentResult(
            session_id=asess.id,
            student_id=student.id,
            subject_id=subj_id,
            topic_id=top_id,
            subject_name_snapshot="Python Programming",
            topic_name_snapshot="Decorators",
            difficulty_level="Beginner",
            total_questions=1,
            answered_questions=1,
            unanswered_questions=0,
            correct_count=0,
            incorrect_count=1,
            earned_marks=0,
            total_marks=1,
            percentage=0.0,
            derived_knowledge_level="Beginner",
            feedback_summary="Weak topic.",
        )
    )

    # Seed an indexed document, linked Phase 4 resource, plan activity, and practice question
    doc = Document(
        student_id=student.id,
        subject_id=subj_id,
        topic_id=top_id,
        title="Decorator Class Notes",
        original_filename="decorators.txt",
        storage_filename="decorators_notes.txt",
        file_type="txt",
        file_size_bytes=50,
        file_hash="abc123",
        status="Indexed",
        chunk_count=1,
    )
    db.add(doc)
    db.flush()

    chunk = DocumentChunk(
        document_id=doc.id,
        student_id=student.id,
        subject_id=subj_id,
        topic_id=top_id,
        chunk_index=0,
        section_heading="Section 1",
        page_range="1-1",
        chunk_text="Decorators wrap callables using functools.wraps to preserve metadata.",
        token_count=10,
        embedding_model="BAAI/bge-small-en-v1.5",
    )
    db.add(chunk)
    db.flush()

    doc_res = LearningResource(
        subject_id=subj_id,
        topic_id=top_id,
        document_id=doc.id,
        created_by_student_id=student.id,
        title="Notes: Decorator Class Notes",
        description="Student document resource",
        resource_type="study_guide",
        difficulty_level="Beginner",
        estimated_minutes=15,
        source_type="student_document",
        content_excerpt="Decorators wrap callables.",
        verification_status="verified",
        is_active=True,
    )
    db.add(doc_res)
    db.flush()

    plan = StudyPlan(
        student_id=student.id,
        title="Temp Plan",
        plan_type="daily",
        start_date=datetime.now(timezone.utc).date(),
        end_date=datetime.now(timezone.utc).date(),
        planned_total_minutes=30,
        status="active",
        version=1,
    )
    db.add(plan)
    db.flush()

    act = StudyPlanActivity(
        plan_id=plan.id,
        student_id=student.id,
        subject_id=subj_id,
        topic_id=top_id,
        resource_id=doc_res.id,
        document_id=doc.id,
        scheduled_date=datetime.now(timezone.utc).date(),
        slot_order=1,
        activity_type="read_material",
        title="Review Decorator Class Notes",
        description="Read uploaded notes on decorators.",
        estimated_minutes=30,
        priority_score=0.70,
        priority_label="high",
        reason="Linked to weak topic.",
        status="pending",
    )
    db.add(act)

    pq = PracticeQuestion(
        student_id=student.id,
        subject_id=subj_id,
        topic_id=top_id,
        document_id=doc.id,
        question_type="mcq",
        question_hash="hash_doc_q1",
        question_text="Why use @functools.wraps in a Python decorator?",
        options_json={"A": "Preserve metadata", "B": "Delete functions", "C": "Skip execution", "D": "Compile bytecode"},
        correct_answer="A",
        explanation="wraps preserves __name__ and __doc__.",
        difficulty_level="Beginner",
        source_citation="[S1] Decorator Class Notes (Section 1)",
        model_name="qwen2.5:3b",
        validation_status="source_supported",
        source_deleted=False,
    )
    db.add(pq)
    db.commit()
    doc_id, chunk_id, doc_res_id, act_id, pq_id = doc.id, chunk.id, doc_res.id, act.id, pq.id
    db.close()

    mock_hit = {
        "citation_label": "S1",
        "chunk_id": chunk_id,
        "document_id": doc_id,
        "document_title": "Decorator Class Notes",
        "page_number": 1,
        "page_range": "1-1",
        "excerpt": "Decorators wrap callables using functools.wraps to preserve metadata.",
        "chunk_text": "Decorators wrap callables using functools.wraps to preserve metadata.",
        "similarity_score": 0.89,
    }
    mock_ret = SimpleNamespace(chunks=[mock_hit], insufficient_evidence=False)
    with patch("backend.services.resource_recommendation_service.retrieve_relevant_chunks", return_value=mock_ret):
        rec_resp = client.get("/api/resources/recommendations", headers=h1)
    assert rec_resp.status_code == 200
    recs = rec_resp.json()["recommendations"]
    assert len(recs) >= 1
    assert any(r.get("document_id") == doc_id for r in recs)

    # Delete the Phase 3 document and verify Phase 4 cleanup/scrubbing
    with patch("backend.services.document_service.get_vector_store", return_value=MagicMock()):
        del_resp = client.delete(f"/api/documents/{doc_id}", headers=h1)
    assert del_resp.status_code == 200

    db2 = SessionLocal()
    try:
        refreshed_res = db2.query(LearningResource).filter(LearningResource.id == doc_res_id).one()
        assert refreshed_res.is_active is False
        assert refreshed_res.document_id is None
        assert db2.query(ResourceRecommendation).filter(ResourceRecommendation.document_id == doc_id).count() == 0
        refreshed_act = db2.query(StudyPlanActivity).filter(StudyPlanActivity.id == act_id).one()
        assert refreshed_act.document_id is None
        assert refreshed_act.resource_unavailable is True
        refreshed_pq = db2.query(PracticeQuestion).filter(PracticeQuestion.id == pq_id).one()
        assert refreshed_pq.document_id is None
        assert refreshed_pq.source_deleted is True
    finally:
        db2.close()
