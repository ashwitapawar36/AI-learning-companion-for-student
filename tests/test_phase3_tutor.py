"""Phase 3 isolated tests for AI Tutor modes, citations, fallbacks, conversations, and feedback."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.config import get_settings
from backend.database import Base, get_db
from backend.main import app
from backend.models.assessment import AssessmentResponse, AssessmentResult, AssessmentSession
from backend.models.question import Question
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.services.ollama_service import OllamaGenerationResult
from backend.services.vector_store_service import StudentVectorStore


@pytest.fixture()
def tutor_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolated SQLite + storage + FAISS + mocked deterministic Ollama generator."""
    db_file = tmp_path / "phase3_tutor.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    upload_dir = tmp_path / "uploads"
    faiss_dir = tmp_path / "vector_indexes"
    upload_dir.mkdir(parents=True, exist_ok=True)
    faiss_dir.mkdir(parents=True, exist_ok=True)

    settings = get_settings()
    monkeypatch.setattr(settings, "document_storage_dir", str(upload_dir))
    monkeypatch.setattr(settings, "faiss_index_dir", str(faiss_dir))

    isolated_store = StudentVectorStore(base_dir=faiss_dir)
    monkeypatch.setattr("backend.services.vector_store_service._DEFAULT_VECTOR_STORE", isolated_store)
    monkeypatch.setattr("backend.services.document_service.get_vector_store", lambda: isolated_store)
    monkeypatch.setattr("backend.services.retrieval_service.get_vector_store", lambda: isolated_store)
    monkeypatch.setattr("backend.services.rag_service.get_vector_store", lambda: isolated_store)
    monkeypatch.setattr("backend.services.tutor_service.get_vector_store", lambda: isolated_store)

    db = TestingSession()
    subj = Subject(name="Database Management Systems", description="Relational DB")
    db.add(subj)
    db.flush()
    topic = Topic(subject_id=subj.id, name="Normalization", description="1NF 2NF 3NF BCNF")
    db.add(topic)
    db.commit()
    subj_id, topic_id = subj.id, topic.id
    db.close()

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield {
            "client": client,
            "session_factory": TestingSession,
            "subject_id": subj_id,
            "topic_id": topic_id,
        }
    app.dependency_overrides.clear()
    engine.dispose()


def _register_login_and_upload(env, email: str = "tutor@example.com"):
    client = env["client"]
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": "Tutor Tester",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert reg.status_code == 201
    token = client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    notes = (
        b"# Database Normalization\n\n"
        b"Second Normal Form (2NF) removes partial dependencies on composite keys. "
        b"Third Normal Form (3NF) removes transitive dependencies between non-prime attributes.\n\n"
        b"ACID transactions guarantee Atomicity, Consistency, Isolation, and Durability via WAL."
    )
    up = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(env["subject_id"]), "topic_id": str(env["topic_id"]), "title": "DBMS Notes"},
        files={"file": ("dbms.txt", notes, "text/plain")},
    )
    assert up.status_code == 201
    return headers, up.json()


def test_tutor_status_modes_grounded_citations_and_fabricated_tag_removal(tutor_env, monkeypatch: pytest.MonkeyPatch) -> None:
    headers, doc = _register_login_and_upload(tutor_env)
    client = tutor_env["client"]

    monkeypatch.setattr("backend.services.tutor_service.check_ollama_health", lambda: (True, True, "Ollama ready"))
    st_resp = client.get("/api/tutor/status", headers=headers)
    assert st_resp.status_code == 200
    st = st_resp.json()
    assert st["ollama_available"] is True
    assert st["indexed_documents_count"] == 1
    assert st["indexed_chunks_count"] >= 1

    modes_resp = client.get("/api/tutor/modes", headers=headers)
    assert modes_resp.status_code == 200
    modes = modes_resp.json()
    assert len(modes["answer_modes"]) == 2
    assert len(modes["response_modes"]) == 8

    captured_calls: list[list[dict[str, str]]] = []

    def fake_ollama(messages: list[dict[str, str]], **kwargs) -> OllamaGenerationResult:
        captured_calls.append(messages)
        return OllamaGenerationResult(
            status="completed",
            content="2NF eliminates partial dependencies while 3NF eliminates transitive dependencies [S1] [S99].",
            model_name="qwen2.5:3b",
            latency_ms=42,
        )

    monkeypatch.setattr("backend.services.rag_service.generate_chat_completion", fake_ollama)

    ask_resp = client.post(
        "/api/tutor/ask",
        headers=headers,
        json={
            "question": "Explain 2NF vs 3NF normalization.",
            "answer_mode": "study_material",
            "response_mode": "step_by_step",
            "subject_id": tutor_env["subject_id"],
            "topic_id": tutor_env["topic_id"],
        },
    )
    assert ask_resp.status_code == 200, ask_resp.text
    data = ask_resp.json()
    assert data["generation_status"] == "completed"
    assert "[S1]" in data["assistant_message"]["content"]
    assert "[S99]" not in data["assistant_message"]["content"]
    assert len(data["citations"]) == 1
    assert data["citations"][0]["document_id"] == doc["id"]
    assert data["citations"][0]["citation_label"] == "S1"
    assert data["general_ai_disclaimer"] is None
    assert "Unverified" in (data.get("fallback_note") or "") or "Removed unverified" in (data.get("fallback_note") or "")

    # Verify prompt used injection delimiters and omitted sensitive student email
    assert len(captured_calls) == 1
    sys_msg = captured_calls[0][0]["content"]
    usr_msg = captured_calls[0][-1]["content"]
    assert "<untrusted_study_material>" in usr_msg
    assert "<untrusted_student_message>" in usr_msg
    assert "tutor@example.com" not in sys_msg


def test_insufficient_evidence_skips_llm_and_general_mode_adds_disclaimer(tutor_env, monkeypatch: pytest.MonkeyPatch) -> None:
    headers, _ = _register_login_and_upload(tutor_env, "abstain@example.com")
    client = tutor_env["client"]
    settings = get_settings()
    orig_thresh = settings.rag_min_similarity_threshold
    llm_called = 0

    def fake_ollama(messages, **kwargs):
        nonlocal llm_called
        llm_called += 1
        return OllamaGenerationResult(
            status="completed",
            content="General explanation: Photosynthesis converts light energy into glucose.",
            model_name="qwen2.5:3b",
            latency_ms=30,
        )

    monkeypatch.setattr("backend.services.rag_service.generate_chat_completion", fake_ollama)

    try:
        settings.rag_min_similarity_threshold = 0.72
        strict_resp = client.post(
            "/api/tutor/ask",
            headers=headers,
            json={
                "question": "Explain chloroplast light reactions in photosynthesis.",
                "answer_mode": "study_material",
                "response_mode": "explain_concept",
            },
        )
        assert strict_resp.status_code == 200
        s_data = strict_resp.json()
        assert s_data["generation_status"] == "insufficient_evidence"
        assert s_data["insufficient_evidence"] is True
        assert s_data["citations"] == []
        assert llm_called == 0  # LLM must not be invoked on insufficient evidence

        gen_resp = client.post(
            "/api/tutor/ask",
            headers=headers,
            json={
                "question": "Explain chloroplast light reactions in photosynthesis.",
                "answer_mode": "general_ai",
                "response_mode": "simple_language",
            },
        )
        assert gen_resp.status_code == 200
        g_data = gen_resp.json()
        assert g_data["generation_status"] == "completed"
        assert g_data["general_ai_disclaimer"] is not None
        assert llm_called == 1
    finally:
        settings.rag_min_similarity_threshold = orig_thresh


def test_ollama_offline_fallback_and_conversations_feedback_adaptation(tutor_env, monkeypatch: pytest.MonkeyPatch) -> None:
    headers, doc = _register_login_and_upload(tutor_env, "conv@example.com")
    client = tutor_env["client"]

    # Seed low assessment score (< 60%) on topic_id -> auto adapts difficulty to Beginner
    db = tutor_env["session_factory"]()
    try:
        student = db.query(Student).filter(Student.email == "conv@example.com").first()
        assert student is not None
        q = Question(
            subject_id=tutor_env["subject_id"],
            topic_id=tutor_env["topic_id"],
            question_hash="hash_2nf_test_001",
            difficulty_level="Intermediate",
            question_text="What does 2NF eliminate?",
            option_a="Partial dependencies",
            option_b="Indexes",
            option_c="Foreign keys",
            option_d="Joins",
            correct_option="A",
            explanation="2NF removes partial dependencies on composite primary keys.",
        )
        db.add(q)
        db.flush()
        sess = AssessmentSession(
            student_id=student.id,
            subject_id=tutor_env["subject_id"],
            topic_id=tutor_env["topic_id"],
            difficulty_level="Intermediate",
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
                selected_option="B",
                is_correct=False,
                marks_awarded=0,
                subject_name_snapshot="Database Management Systems",
                topic_id_snapshot=tutor_env["topic_id"],
                topic_name_snapshot="Normalization",
                difficulty_snapshot="Intermediate",
                question_text_snapshot=q.question_text,
                option_a_snapshot=q.option_a,
                option_b_snapshot=q.option_b,
                option_c_snapshot=q.option_c,
                option_d_snapshot=q.option_d,
                correct_option_snapshot="A",
                explanation_snapshot=q.explanation,
                marks_snapshot=1,
            )
        )
        db.add(
            AssessmentResult(
                session_id=sess.id,
                student_id=student.id,
                subject_id=tutor_env["subject_id"],
                topic_id=tutor_env["topic_id"],
                subject_name_snapshot="Database Management Systems",
                topic_name_snapshot="Normalization",
                difficulty_level="Intermediate",
                total_questions=1,
                answered_questions=1,
                unanswered_questions=0,
                correct_count=0,
                incorrect_count=1,
                earned_marks=0,
                total_marks=1,
                percentage=0.0,
                derived_knowledge_level="Beginner",
                feedback_summary="Review 2NF and 3NF.",
            )
        )
        db.commit()
    finally:
        db.close()

    # Simulate Ollama offline -> graceful fallback preserving retrieved excerpts
    monkeypatch.setattr(
        "backend.services.rag_service.generate_chat_completion",
        lambda **kwargs: OllamaGenerationResult(
            status="ollama_unavailable",
            content="",
            model_name="qwen2.5:3b",
            latency_ms=5,
            error_detail="Ollama offline",
        ),
    )

    fallback_resp = client.post(
        "/api/tutor/ask",
        headers=headers,
        json={
            "question": "Explain Second Normal Form.",
            "answer_mode": "study_material",
            "response_mode": "exam_revision",
            "subject_id": tutor_env["subject_id"],
            "topic_id": tutor_env["topic_id"],
        },
    )
    assert fallback_resp.status_code == 200
    f_data = fallback_resp.json()
    assert f_data["generation_status"] == "ollama_unavailable"
    assert f_data["effective_difficulty"] == "Beginner"
    assert "Relevant excerpts retrieved" in f_data["assistant_message"]["content"]
    assert len(f_data["citations"]) >= 1
    conv_id = f_data["conversation_id"]
    msg_id = f_data["assistant_message"]["id"]

    # Feedback submission
    fb_resp = client.post(
        f"/api/tutor/messages/{msg_id}/feedback",
        headers=headers,
        json={"feedback_type": "helpful", "comment": "Excerpts helped!"},
    )
    assert fb_resp.status_code == 201
    assert fb_resp.json()["feedback_type"] == "helpful"

    # Summary endpoint reflects interaction & helpful count
    sum_resp = client.get("/api/tutor/interactions/summary", headers=headers)
    assert sum_resp.status_code == 200
    s_json = sum_resp.json()
    assert s_json["total_interactions"] == 1
    assert s_json["helpful_feedback_count"] == 1

    # Conversation CRUD (list, detail, rename, delete)
    list_c = client.get("/api/conversations", headers=headers)
    assert list_c.status_code == 200 and list_c.json()["total_count"] == 1

    rename_c = client.patch(
        f"/api/conversations/{conv_id}",
        headers=headers,
        json={"title": "DBMS Revision Thread"},
    )
    assert rename_c.status_code == 200
    assert rename_c.json()["title"] == "DBMS Revision Thread"

    msgs_c = client.get(f"/api/conversations/{conv_id}/messages", headers=headers)
    assert msgs_c.status_code == 200 and len(msgs_c.json()) == 2

    del_c = client.delete(f"/api/conversations/{conv_id}", headers=headers)
    assert del_c.status_code == 200
    assert client.get(f"/api/conversations/{conv_id}", headers=headers).status_code == 404
