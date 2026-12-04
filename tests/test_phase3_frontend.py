"""Isolated Streamlit AppTest checks for Phase 3 Study Materials, AI Tutor, Chat History, and Dashboard."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "frontend" / "app.py"

SAMPLE_STUDENT = {
    "id": 1,
    "full_name": "Neha Verma",
    "email": "neha@example.edu",
    "academic_level": "Undergraduate - Year 2",
    "course_or_stream": "Computer Science",
    "learning_preferences": {},
    "account_status": "active",
    "profile": {
        "preferred_learning_style": "Step-by-Step",
        "preferred_explanation_difficulty": "intermediate",
        "daily_study_goal": 60,
        "areas_of_interest": ["Python"],
        "subjects_studied": ["Python Programming"],
        "preferred_learning_language": "English",
        "self_assessed_knowledge_level": "Intermediate",
        "preferred_learning_pace": "moderate",
    },
}

SAMPLE_DOCUMENTS = [
    {
        "id": 11,
        "student_id": 1,
        "subject_id": 1,
        "subject_name": "Python Programming",
        "topic_id": 1,
        "topic_name": "Decorators",
        "title": "Python Decorators Notes",
        "original_filename": "decorators.txt",
        "file_type": "txt",
        "file_size_bytes": 2048,
        "status": "Indexed",
        "page_count": None,
        "chunk_count": 3,
        "error_message": None,
        "created_at": "2026-12-04T12:00:00Z",
        "updated_at": "2026-12-04T12:00:00Z",
    }
]

SAMPLE_CONVERSATIONS = [
    {
        "id": 21,
        "student_id": 1,
        "subject_id": 1,
        "subject_name": "Python Programming",
        "topic_id": 1,
        "topic_name": "Decorators",
        "document_id": 11,
        "title": "Decorators & Wraps Session",
        "default_answer_mode": "study_material",
        "default_response_mode": "explain_concept",
        "default_difficulty": "Intermediate",
        "message_count": 2,
        "last_message_preview": "Decorators wrap callables cleanly [S1].",
        "created_at": "2026-12-04T12:00:00Z",
        "updated_at": "2026-12-04T12:01:00Z",
    }
]

SAMPLE_CONV_DETAIL = {
    **SAMPLE_CONVERSATIONS[0],
    "messages": [
        {
            "id": 101,
            "conversation_id": 21,
            "role": "user",
            "content": "Why use @functools.wraps?",
            "answer_mode": "study_material",
            "response_mode": "explain_concept",
            "difficulty_level": "Intermediate",
            "generation_status": "completed",
            "model_name": None,
            "latency_ms": 0,
            "citations": [],
            "created_at": "2026-12-04T12:00:00Z",
        },
        {
            "id": 102,
            "conversation_id": 21,
            "role": "assistant",
            "content": "It preserves function metadata such as __name__ and __doc__ [S1].",
            "answer_mode": "study_material",
            "response_mode": "explain_concept",
            "difficulty_level": "Intermediate",
            "generation_status": "completed",
            "model_name": "qwen2.5:3b",
            "latency_ms": 800,
            "citations": [
                {
                    "id": 501,
                    "document_id": 11,
                    "chunk_id": 301,
                    "citation_label": "S1",
                    "document_title": "Python Decorators Notes",
                    "page_number": 1,
                    "page_range": "1",
                    "section_heading": "Decorators",
                    "excerpt": "Always apply @functools.wraps(func) inside custom decorators.",
                    "similarity_score": 0.87,
                    "source_deleted": False,
                }
            ],
            "created_at": "2026-12-04T12:01:00Z",
        },
    ],
}


def _mock_backend(method: str, url: str, **kwargs: object) -> MagicMock:
    resp = MagicMock()
    resp.ok = True
    resp.status_code = 200
    if url.endswith("/health"):
        resp.json.return_value = {"status": "ok", "application": "AI Learning Companion"}
    elif url.endswith("/health/database"):
        resp.json.return_value = {"status": "ok", "detail": "Database connection successful."}
    elif url.endswith("/api/auth/me"):
        resp.json.return_value = SAMPLE_STUDENT
    elif url.endswith("/api/learning/profile"):
        resp.json.return_value = {**SAMPLE_STUDENT["profile"], "profile_completion_percentage": 90}
    elif url.endswith("/api/learning/performance"):
        resp.json.return_value = {"has_assessments": False, "total_assessments_completed": 0}
    elif url.endswith("/api/learning/recommendations"):
        resp.json.return_value = {"recommendations": [], "next_suggested_activity": "Ask AI Tutor"}
    elif url.endswith("/api/assessments/history"):
        resp.json.return_value = []
    elif url.endswith("/api/subjects"):
        resp.json.return_value = [{"id": 1, "name": "Python Programming", "description": "Python"}]
    elif "/api/subjects/1/topics" in url:
        resp.json.return_value = {"subject_id": 1, "topics": [{"id": 1, "name": "Decorators"}]}
    elif "/api/documents/11/preview" in url:
        resp.json.return_value = {
            "document_id": 11,
            "title": "Python Decorators Notes",
            "status": "Indexed",
            "total_chunks": 3,
            "chunks": [
                {
                    "id": 301,
                    "chunk_index": 0,
                    "chunk_text": "Decorators wrap functions cleanly.",
                    "page_number": 1,
                    "page_range": "1",
                    "section_heading": "Decorators",
                    "token_count": 12,
                }
            ],
        }
    elif "/api/documents/11" in url and method.upper() == "DELETE":
        resp.json.return_value = {
            "message": "Deleted study material 'Python Decorators Notes'.",
            "document_id": 11,
            "removed_vectors": 3,
            "redacted_citations": 1,
            "warning": "Chat responses remain unless conversation deleted.",
        }
    elif "/api/documents" in url:
        resp.json.return_value = {"documents": SAMPLE_DOCUMENTS, "total_count": 1}
    elif url.endswith("/api/tutor/status"):
        resp.json.return_value = {
            "ollama_available": True,
            "model_configured": "qwen2.5:3b",
            "model_available": True,
            "embedding_model": "BAAI/bge-small-en-v1.5",
            "embedding_dimension": 384,
            "indexed_documents_count": 1,
            "indexed_chunks_count": 3,
            "vector_index_sync_status": "ready",
            "status_message": "Ollama online with model 'qwen2.5:3b' ready.",
        }
    elif url.endswith("/api/tutor/modes"):
        resp.json.return_value = {
            "answer_modes": [
                {"key": "study_material", "label": "Study Material Mode (Strict RAG)", "description": ""},
                {"key": "general_ai", "label": "General AI Tutor Mode", "description": ""},
            ],
            "response_modes": [
                {"key": "explain_concept", "label": "Explain Concept", "description": ""},
                {"key": "simple_language", "label": "Simple Language", "description": ""},
            ],
            "difficulties": ["Beginner", "Intermediate", "Advanced"],
        }
    elif url.endswith("/api/tutor/interactions/summary"):
        resp.json.return_value = {
            "total_interactions": 4,
            "study_material_questions": 3,
            "general_ai_questions": 1,
            "helpful_feedback_count": 2,
            "recent_topics": ["Decorators"],
            "mode_breakdown": {"explain_concept": 4},
        }
    elif url.endswith("/api/conversations"):
        resp.json.return_value = {"conversations": SAMPLE_CONVERSATIONS, "total_count": 1}
    elif "/api/conversations/21" in url and method.upper() == "PATCH":
        resp.json.return_value = {**SAMPLE_CONVERSATIONS[0], "title": "Updated Title"}
    elif "/api/conversations/21" in url:
        resp.json.return_value = SAMPLE_CONV_DETAIL
    elif "/feedback" in url and method.upper() == "POST":
        resp.status_code = 201
        resp.json.return_value = {
            "id": 1,
            "student_id": 1,
            "conversation_id": 21,
            "message_id": 102,
            "feedback_type": "helpful",
            "comment": None,
            "created_at": "2026-12-04T12:02:00Z",
        }
    else:
        resp.json.return_value = {}
    return resp


def test_unauthenticated_phase3_pages_show_auth_guard() -> None:
    with patch("frontend.utils.api_client.requests.request", side_effect=_mock_backend):
        for page_name in ("My Study Materials", "AI Tutor", "Chat History"):
            at = AppTest.from_file(str(APP_PATH), default_timeout=15)
            at.run()
            at.session_state["active_page"] = page_name
            at.run()
            assert len(at.warning) >= 1
            assert "Authentication required" in at.warning[0].value


def test_dashboard_and_phase3_pages_render_for_authenticated_student() -> None:
    with patch("frontend.utils.api_client.requests.request", side_effect=_mock_backend):
        # 1. Dashboard renders Phase 3 Study Materials & AI Tutor Overview
        at = AppTest.from_file(str(APP_PATH), default_timeout=15)
        at.session_state["access_token"] = "jwt-token"
        at.session_state["current_student"] = SAMPLE_STUDENT
        at.run()
        assert not at.exception
        all_markdown = "\n".join(m.value for m in at.markdown)
        assert "Study Materials & AI Tutor Overview" in "\n".join(s.value for s in at.subheader)
        assert "Welcome back, Neha Verma!" in all_markdown

        # 2. My Study Materials page renders indexed documents & preview
        next(b for b in at.sidebar.button if b.key == "nav_btn_My Study Materials").click().run()
        assert not at.exception
        assert "Python Decorators Notes" in "\n".join(m.value for m in at.markdown)
        preview_btns = [b for b in at.button if b.label == "Preview"]
        assert preview_btns
        preview_btns[0].click().run()
        assert not at.exception
        assert "Chunk Preview" in "\n".join(m.value for m in at.markdown)

        # 3. Chat History page renders conversation list & opens AI Tutor
        next(b for b in at.sidebar.button if b.key == "nav_btn_Chat History").click().run()
        assert not at.exception
        assert "Decorators & Wraps Session" in "\n".join(m.value for m in at.markdown)
        open_btns = [b for b in at.button if b.label == "Open"]
        assert open_btns
        open_btns[0].click().run()
        assert not at.exception

        # 4. AI Tutor now displays loaded conversation + validated [S1] citation + feedback
        all_md_tutor = "\n".join(m.value for m in at.markdown)
        assert "Why use @functools.wraps?" in all_md_tutor
        assert "Python Decorators Notes" in all_md_tutor
        helpful_btns = [b for b in at.button if "Helpful" in b.label]
        assert helpful_btns
        helpful_btns[0].click().run()
        assert not at.exception
