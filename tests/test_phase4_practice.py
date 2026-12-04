"""Phase 4 isolated tests for RAG Practice Question Generation and Adaptive Practice Sessions."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.assessment import AssessmentResult
from backend.models.document import Document
from backend.models.document_chunk import DocumentChunk
from backend.models.practice import PracticeQuestion
from backend.models.question import Question
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.services.practice_generation_service import validate_generated_question_candidate


@pytest.fixture()
def practice_env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p4_practice.db'}",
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

    bank_questions = [
        Question(
            subject_id=subj.id,
            topic_id=top.id,
            question_hash=f"p4_beg_{i}",
            difficulty_level="Beginner",
            question_text=f"Validated Beginner Q{i}: What syntax applies a decorator in Python?",
            option_a="@decorator",
            option_b="#decorator",
            option_c="$decorator",
            option_d="%decorator",
            correct_option="A",
            explanation="Python uses @decorator above the function definition.",
        )
        for i in range(1, 9)
    ] + [
        Question(
            subject_id=subj.id,
            topic_id=top.id,
            question_hash=f"p4_int_{i}",
            difficulty_level="Intermediate",
            question_text=f"Validated Intermediate Q{i}: What preserves wrapped metadata?",
            option_a="functools.wraps",
            option_b="sys.exit",
            option_c="json.dumps",
            option_d="math.sqrt",
            correct_option="A",
            explanation="functools.wraps copies __name__ and __doc__.",
        )
        for i in range(1, 9)
    ]
    db.add_all(bank_questions)
    db.commit()
    ids = {"subject_id": subj.id, "topic_id": top.id, "bank_count": len(bank_questions)}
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
            "full_name": "Practice Student",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]


def test_validate_generated_question_candidate_rules() -> None:
    sources = {
        "S1": {
            "document_id": 1,
            "document_title": "Decorators.txt",
            "page_number": 1,
            "page_range": "1-1",
            "excerpt": "functools.wraps copies __name__ and __doc__ metadata onto wrapper functions.",
        }
    }
    dup = validate_generated_question_candidate(
        {
            "question_text": "What does @wraps do in decorators?",
            "options": {"A": "Same text", "B": "same text", "C": "Other", "D": "Fourth"},
            "correct_answer": "A",
            "explanation": "Preserves metadata across wrapper calls.",
            "source_label": "S1",
        },
        "mcq",
        sources,
    )
    assert dup is None

    bad_src = validate_generated_question_candidate(
        {
            "question_text": "What does @wraps do in decorators?",
            "options": {"A": "One", "B": "Two", "C": "Three", "D": "Four"},
            "correct_answer": "A",
            "explanation": "Preserves metadata across wrapper calls.",
            "source_label": "S99",
        },
        "mcq",
        sources,
    )
    assert bad_src is None

    valid = validate_generated_question_candidate(
        {
            "question_text": "Which helper preserves a wrapped function's __name__ attribute?",
            "options": {"A": "functools.wraps", "B": "os.walk", "C": "re.match", "D": "time.sleep"},
            "correct_answer": "A",
            "hint": "Look in functools.",
            "explanation": "functools.wraps copies metadata onto the wrapper.",
            "source_label": "S1",
        },
        "mcq",
        sources,
    )
    assert valid is not None
    assert valid["correct_answer"] == "A"
    assert "[S1] Decorators.txt" in valid["source_citation"]


def test_rag_generation_separation_and_ollama_fallback(practice_env, tmp_path: Path) -> None:
    client = practice_env["client"]
    tok = _reg_login(client, "gen1@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    SessionLocal = practice_env["session_factory"]
    db = SessionLocal()
    student = db.query(Student).filter(Student.email == "gen1@example.com").one()
    doc = Document(
        student_id=student.id,
        subject_id=practice_env["subject_id"],
        topic_id=practice_env["topic_id"],
        title="Decorator Notes",
        original_filename="notes.txt",
        storage_filename="notes_store.txt",
        file_type="txt",
        file_size_bytes=50,
        file_hash="h1",
        status="Indexed",
        chunk_count=1,
    )
    db.add(doc)
    db.flush()
    db.add(
        DocumentChunk(
            document_id=doc.id,
            student_id=student.id,
            subject_id=practice_env["subject_id"],
            topic_id=practice_env["topic_id"],
            chunk_index=0,
            section_heading="Sec 1",
            page_range="1-1",
            chunk_text="Decorators wrap functions cleanly with functools.wraps.",
            token_count=10,
            embedding_model="BAAI/bge-small-en-v1.5",
        )
    )
    db.commit()
    doc_id = doc.id
    db.close()

    retrieved_chunk = {
        "citation_label": "S1",
        "chunk_id": 1,
        "document_id": doc_id,
        "document_title": "Decorator Notes",
        "page_number": 1,
        "page_range": "1-1",
        "excerpt": "Decorators wrap functions cleanly with functools.wraps.",
        "chunk_text": "Decorators wrap functions cleanly with functools.wraps.",
        "similarity_score": 0.88,
    }
    retrieved = SimpleNamespace(chunks=[retrieved_chunk], insufficient_evidence=False)
    llm_json = json.dumps(
        [
            {
                "question_text": "According to Decorator Notes, what preserves wrapped function metadata?",
                "options": {
                    "A": "functools.wraps",
                    "B": "print()",
                    "C": "list.append",
                    "D": "dict.keys",
                },
                "correct_answer": "A",
                "hint": "Check the functools module.",
                "explanation": "functools.wraps updates the wrapper to look like the wrapped function.",
                "source_label": "S1",
            }
        ]
    )

    mock_ok = SimpleNamespace(status="completed", content=llm_json, error_detail=None, model_name="qwen2.5:3b")
    with (
        patch("backend.services.practice_generation_service.retrieve_relevant_chunks", return_value=retrieved),
        patch("backend.services.practice_generation_service.generate_chat_completion", return_value=mock_ok),
    ):
        resp = client.post(
            "/api/practice/generate",
            headers=hdr,
            json={
                "subject_id": practice_env["subject_id"],
                "topic_id": practice_env["topic_id"],
                "question_type": "mcq",
                "difficulty_level": "Beginner",
                "count": 1,
            },
        )
    assert resp.status_code == 200
    body = resp.json()
    assert body["used_bank_fallback"] is False
    assert len(body["generated_questions"]) == 1
    assert body["generated_questions"][0]["validation_status"] == "source_supported"

    db2 = SessionLocal()
    try:
        assert db2.query(Question).count() == practice_env["bank_count"]
        assert db2.query(PracticeQuestion).count() == 1
    finally:
        db2.close()

    mock_down = SimpleNamespace(status="failed", content="", error_detail="Ollama offline", model_name="qwen2.5:3b")
    with (
        patch("backend.services.practice_generation_service.retrieve_relevant_chunks", return_value=retrieved),
        patch("backend.services.practice_generation_service.generate_chat_completion", return_value=mock_down),
    ):
        fb = client.post(
            "/api/practice/generate",
            headers=hdr,
            json={
                "subject_id": practice_env["subject_id"],
                "topic_id": practice_env["topic_id"],
                "question_type": "mcq",
                "difficulty_level": "Beginner",
                "count": 2,
            },
        )
    assert fb.status_code == 200
    assert fb.json()["used_bank_fallback"] is True
    assert "Ollama" in (fb.json()["fallback_reason"] or "")


def test_adaptive_practice_concealment_duplicate_submit_progression_and_retry(practice_env) -> None:
    client = practice_env["client"]
    tok = _reg_login(client, "adapt1@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    s1 = client.post(
        "/api/practice/start",
        headers=hdr,
        json={
            "subject_id": practice_env["subject_id"],
            "topic_id": practice_env["topic_id"],
            "difficulty_level": "Beginner",
            "question_count": 4,
            "include_generated": False,
        },
    )
    assert s1.status_code == 201
    s1_data = s1.json()
    assert s1_data["actual_count"] == 4
    for q in s1_data["questions"]:
        assert "correct_answer" not in q
        assert "explanation" not in q

    sid1 = s1_data["session_id"]
    fetched = client.get(f"/api/practice/{sid1}", headers=hdr).json()
    assert all("correct_answer" not in q for q in fetched["questions"])

    ans1 = [{"slot_index": q["slot_index"], "student_answer": "A"} for q in s1_data["questions"]]
    sub1 = client.post(f"/api/practice/{sid1}/submit", headers=hdr, json={"answers": ans1})
    assert sub1.status_code == 200
    r1 = sub1.json()
    assert r1["score_percentage"] == 100.0
    assert r1["recommended_next_difficulty"] == "Beginner"

    dup_sub = client.post(f"/api/practice/{sid1}/submit", headers=hdr, json={"answers": ans1})
    assert dup_sub.status_code == 409

    s2 = client.post(
        "/api/practice/start",
        headers=hdr,
        json={
            "subject_id": practice_env["subject_id"],
            "topic_id": practice_env["topic_id"],
            "difficulty_level": "Beginner",
            "question_count": 4,
            "include_generated": False,
        },
    ).json()
    sub2 = client.post(
        f"/api/practice/{s2['session_id']}/submit",
        headers=hdr,
        json={"answers": [{"slot_index": q["slot_index"], "student_answer": "A"} for q in s2["questions"]]},
    ).json()
    assert sub2["recommended_next_difficulty"] == "Intermediate"
    assert "Promoted" in (sub2["adaptation_reason"] or "")

    s3 = client.post(
        "/api/practice/start",
        headers=hdr,
        json={
            "subject_id": practice_env["subject_id"],
            "topic_id": practice_env["topic_id"],
            "difficulty_level": "Intermediate",
            "question_count": 4,
            "include_generated": False,
        },
    ).json()
    ans3 = [
        {"slot_index": 0, "student_answer": "A"},
        {"slot_index": 1, "student_answer": "B"},
        {"slot_index": 2, "student_answer": "B"},
        {"slot_index": 3, "student_answer": "B"},
    ]
    sub3 = client.post(f"/api/practice/{s3['session_id']}/submit", headers=hdr, json={"answers": ans3}).json()
    assert sub3["score_percentage"] == 25.0
    assert sub3["recommended_next_difficulty"] == "Beginner"

    retry = client.post(
        "/api/practice/start",
        headers=hdr,
        json={
            "subject_id": practice_env["subject_id"],
            "topic_id": practice_env["topic_id"],
            "retry_session_id": s3["session_id"],
            "question_count": 4,
        },
    )
    assert retry.status_code == 201
    assert retry.json()["actual_count"] == 3

    db = practice_env["session_factory"]()
    try:
        assert db.query(AssessmentResult).count() == 0
    finally:
        db.close()
