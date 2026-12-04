"""Isolated Streamlit AppTest checks for redesigned Landing Page, AI Mentor, Advanced Analytics & Sidebar."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "frontend" / "app.py"

SAMPLE_STUDENT = {
    "id": 1,
    "full_name": "Aanya Sen",
    "email": "aanya@example.edu",
    "academic_level": "Undergraduate - Year 3",
    "course_or_stream": "Computer Science",
    "learning_preferences": {},
    "account_status": "active",
    "profile": {
        "preferred_learning_style": "Step-by-Step",
        "preferred_explanation_difficulty": "intermediate",
        "daily_study_goal": 60,
        "areas_of_interest": ["Databases"],
        "subjects_studied": ["Database Management Systems"],
        "preferred_learning_language": "English",
        "self_assessed_knowledge_level": "Intermediate",
        "preferred_learning_pace": "moderate",
    },
}

SAMPLE_MENTOR_OVERVIEW = {
    "student_name": "Aanya Sen",
    "has_learning_history": True,
    "overall_status_label": "Targeted Support Recommended",
    "heuristic_disclaimer": "Heuristic guidance based on recorded study signals.",
    "active_checkin": None,
    "teaching_strategy": {
        "strategy_key": "simpler_alternative_examples",
        "strategy_title": "Plain-Language & Worked Example Support",
        "is_overridden": False,
        "override_key": None,
        "recommended_response_mode": "simple_language",
        "recommended_response_mode_label": "Simple Language",
        "recommended_difficulty": "Beginner",
        "recommended_session_minutes": 20,
        "rationale": ["Check-in requested simpler explanation."],
        "pedagogical_tactics": ["Use plain language and solved examples."],
    },
    "top_recommendations": [
        {
            "id": 1,
            "action_type": "targeted_practice",
            "title": "Support needed on Database Normalization",
            "subject_id": 1,
            "subject_name": "Database Management Systems",
            "topic_id": 2,
            "topic_name": "Database Normalization",
            "priority": "high",
            "reason": "Low diagnostic accuracy.",
            "evidence_summary": "Diagnostic: 35% | Practice: 40%",
            "suggested_next_step": "Review 2NF and 3NF examples.",
            "target_page": "AI Tutor",
            "status": "active",
        }
    ],
    "topics_needing_attention": [
        {
            "topic_id": 2,
            "topic_name": "Database Normalization",
            "subject_id": 1,
            "subject_name": "Database Management Systems",
            "indicator_level": "Needs additional support",
            "is_unassessed": False,
            "evidence_strength": "Emerging",
            "assessment_accuracy": 35.0,
            "practice_accuracy": 40.0,
            "confusion_signals": 1,
            "missed_activities_count": 1,
            "reasons": ["Low diagnostic accuracy (35%)."],
            "recommended_actions": ["Review in AI Tutor."],
        }
    ],
    "all_difficulty_indicators": [
        {
            "topic_id": 2,
            "topic_name": "Database Normalization",
            "subject_id": 1,
            "subject_name": "Database Management Systems",
            "indicator_level": "Needs additional support",
            "is_unassessed": False,
            "evidence_strength": "Emerging",
            "assessment_accuracy": 35.0,
            "practice_accuracy": 40.0,
            "confusion_signals": 1,
            "missed_activities_count": 1,
            "reasons": ["Low diagnostic accuracy (35%)."],
            "recommended_actions": ["Review in AI Tutor."],
        }
    ],
    "topic_states": [],
    "learning_path": {
        "current_position_label": "0 proficient · 1 need attention · 0 unassessed",
        "completed_or_proficient_count": 0,
        "attention_needed_count": 1,
        "unassessed_count": 0,
        "total_topics": 1,
        "nodes": [
            {
                "order_index": 1,
                "subject_id": 1,
                "subject_name": "Database Management Systems",
                "topic_id": 2,
                "topic_name": "Database Normalization",
                "node_status": "Needs Support",
                "indicator_level": "Needs additional support",
                "prerequisite_topic_names": ["Functional Dependencies"],
                "suggested_practice_difficulty": "Beginner",
                "revision_status": "due",
                "suggested_resources": ["PostgreSQL DDL Guide"],
                "uploaded_materials_count": 1,
                "recommended_action": "Review in AI Tutor.",
                "target_page": "AI Tutor",
            }
        ],
    },
    "analytics": {
        "practice_trend": [
            {
                "session_id": 1,
                "date": "2026-12-04",
                "subject": "Database Management Systems",
                "topic": "Database Normalization",
                "difficulty": "Beginner",
                "score_percentage": 40.0,
            }
        ],
        "planned_vs_completed_weekly": {"planned_minutes": 120, "completed_minutes": 60},
        "study_consistency_days_last_7": 3,
        "active_goals_count": 1,
        "completed_goals_count": 0,
        "average_goal_progress_percent": 40.0,
        "revision_completed_count": 1,
        "revision_due_or_overdue_count": 1,
        "difficulty_indicator_counts": {
            "Insufficient evidence": 0,
            "On track": 0,
            "Needs attention": 0,
            "Needs additional support": 1,
        },
        "recent_learning_events": [
            {"type": "Adaptive Practice", "title": "Database Normalization", "detail": "Beginner · 40.0%", "timestamp": "2026-12-04T12:00:00Z"}
        ],
    },
    "progress_feedback": ["1 topic shows multiple difficulty signals."],
}


def _mock_mentor_api(method: str, url: str, **_: object) -> MagicMock:
    resp = MagicMock()
    resp.ok = True
    resp.status_code = 200
    if url.endswith("/health"):
        resp.json.return_value = {"status": "ok", "application": "AI Learning Companion"}
    elif url.endswith("/health/database"):
        resp.json.return_value = {"status": "ok", "detail": "Database connection successful."}
    elif url.endswith("/api/auth/me") or url.endswith("/api/students/profile"):
        resp.json.return_value = SAMPLE_STUDENT
    elif url.endswith("/api/mentor/overview"):
        resp.json.return_value = SAMPLE_MENTOR_OVERVIEW
    elif url.endswith("/api/mentor/strategy"):
        resp.json.return_value = SAMPLE_MENTOR_OVERVIEW["teaching_strategy"]
    elif url.endswith("/api/mentor/summary"):
        resp.json.return_value = {
            "summary_text": "Focus on Normalization step-by-step.",
            "source": "deterministic",
            "model_name": None,
            "generated_at": "2026-12-04T12:00:00Z",
        }
    elif url.endswith("/api/subjects"):
        resp.json.return_value = [{"id": 1, "name": "Database Management Systems", "description": "DBMS", "topics": []}]
    elif "/topics" in url:
        resp.json.return_value = {"topics": [{"id": 2, "subject_id": 1, "name": "Database Normalization", "description": "1NF-BCNF"}]}
    elif url.endswith("/api/learning/performance"):
        resp.json.return_value = {"has_assessments": False, "self_assessed_knowledge_level": "Intermediate"}
    elif url.endswith("/api/learning-profile"):
        resp.json.return_value = {"daily_study_goal": 60, "profile_completion_percentage": 90}
    elif url.endswith("/api/study/progress"):
        resp.json.return_value = {
            "completed_study_minutes_today": 25,
            "daily_goal_minutes": 60,
            "completed_study_minutes_week": 60,
            "weekly_target_minutes": 420,
            "completed_activities_count": 2,
            "pending_activities_count": 3,
            "missed_activities_count": 0,
            "average_goal_progress": 40.0,
            "practice_sessions_completed": 1,
            "revisions_completed_count": 1,
            "revisions_due_count": 1,
            "resources_completed_count": 1,
            "feedback_highlights": ["Consistent weekly effort."],
        }
    elif url.endswith("/api/reminders"):
        resp.json.return_value = {"reminders": [], "in_app_only_notice": "In-app only."}
    elif url.endswith("/api/tutor/status"):
        resp.json.return_value = {"ollama_available": False, "model_configured": "qwen2.5:3b", "model_available": False, "indexed_documents_count": 0, "indexed_chunks_count": 0}
    elif url.endswith("/api/tutor/interactions/summary"):
        resp.json.return_value = {"total_interactions": 0, "recent_topics": []}
    elif url.endswith("/api/documents"):
        resp.json.return_value = {"documents": [], "total_count": 0}
    elif url.endswith("/api/conversations"):
        resp.json.return_value = {"conversations": [], "total_count": 0}
    elif "/api/goals" in url:
        resp.json.return_value = {"goals": [], "total_count": 0}
    elif url.endswith("/api/study-plans/today"):
        resp.json.return_value = {"activities": []}
    elif url.endswith("/api/revision/due"):
        resp.json.return_value = {"due_today": [], "overdue": []}
    elif "/api/resources/recommendations" in url:
        resp.json.return_value = {"recommendations": []}
    elif url.endswith("/api/assessments/history") or url.endswith("/api/learning/recommendations"):
        resp.json.return_value = [] if "history" in url else {"recommendations": []}
    else:
        resp.json.return_value = {}
    return resp


def test_clean_landing_page_and_ai_mentor_auth_guard() -> None:
    """Landing page omits obsolete Coming Soon/phase clutter; unauthenticated AI Mentor blocks cleanly."""
    with patch("frontend.utils.api_client.requests.request", side_effect=_mock_mentor_api):
        at = AppTest.from_file(APP_PATH, default_timeout=25).run()
        assert not at.exception
        all_md = "\n".join(m.value for m in at.markdown)
        assert "Coming Soon" not in all_md
        assert "Planned Features Roadmap" not in all_md
        assert len(at.sidebar.button) == 3  # Home, Login, Register only
        assert all("·" not in b.label for b in at.sidebar.button)

        at2 = AppTest.from_file(APP_PATH, default_timeout=25)
        at2.session_state["active_page"] = "AI Mentor"
        at2.run()
        assert not at2.exception
        assert any("Authentication required" in w.value for w in at2.warning)


def test_authenticated_mentor_dashboard_tutor_and_analytics_render() -> None:
    """Authenticated Dashboard, AI Mentor, AI Tutor, Study Progress & Performance render cleanly."""
    with patch("frontend.utils.api_client.requests.request", side_effect=_mock_mentor_api):
        for page in ("Dashboard", "AI Mentor", "AI Tutor", "Study Progress", "My Performance"):
            at = AppTest.from_file(APP_PATH, default_timeout=25)
            at.session_state["access_token"] = "jwt-token"
            at.session_state["current_student"] = SAMPLE_STUDENT
            at.session_state["active_page"] = page
            at.run()
            assert not at.exception, f"Exception on {page}: {at.exception}"

        # Verify AI Mentor summary trigger renders cleanly
        at_m = AppTest.from_file(APP_PATH, default_timeout=25)
        at_m.session_state["access_token"] = "jwt-token"
        at_m.session_state["current_student"] = SAMPLE_STUDENT
        at_m.session_state["active_page"] = "AI Mentor"
        at_m.run()
        sum_btn = next(b for b in at_m.button if b.label == "Generate AI Summary")
        sum_btn.click().run()
        assert not at_m.exception
        assert any("Normalization step-by-step" in i.value for i in at_m.info)


def test_ai_tutor_submit_preserves_new_conversation_and_displays_answer() -> None:
    """Submitting a question on a new AI Tutor chat keeps conversation_id and displays the reply."""
    saved_convs: list[dict] = []
    saved_msgs: list[dict] = []

    def _tutor_router(method: str, url: str, **kwargs: object) -> MagicMock:
        if url.endswith("/api/tutor/status"):
            resp = MagicMock()
            resp.ok = True
            resp.status_code = 200
            resp.json.return_value = {
                "ollama_available": True,
                "model_configured": "qwen2.5:3b",
                "model_available": True,
                "indexed_documents_count": 0,
                "indexed_chunks_count": 0,
            }
            return resp
        if url.endswith("/api/conversations") and method.upper() == "GET":
            resp = MagicMock()
            resp.ok = True
            resp.status_code = 200
            resp.json.return_value = {"conversations": saved_convs, "total_count": len(saved_convs)}
            return resp
        if url.endswith("/api/conversations/99") and method.upper() == "GET":
            resp = MagicMock()
            resp.ok = True
            resp.status_code = 200
            resp.json.return_value = {"id": 99, "title": "What is recursion?", "messages": saved_msgs}
            return resp
        if url.endswith("/api/tutor/ask") and method.upper() == "POST":
            body = kwargs.get("json") or {}
            saved_convs.clear()
            saved_convs.append({"id": 99, "title": body.get("question", "Recursion"), "message_count": 2})
            saved_msgs.clear()
            saved_msgs.extend([
                {"id": 1, "role": "user", "content": body.get("question", "What is recursion?")},
                {
                    "id": 2,
                    "role": "assistant",
                    "content": "Recursion is a function calling itself with a smaller subproblem until reaching a base case.",
                    "answer_mode": body.get("answer_mode", "general_ai"),
                    "response_mode": body.get("response_mode", "explain_concept"),
                    "difficulty_level": "Intermediate",
                    "generation_status": "completed",
                    "citations": [],
                },
            ])
            resp = MagicMock()
            resp.ok = True
            resp.status_code = 200
            resp.json.return_value = {"conversation_id": 99, "user_message": saved_msgs[0], "assistant_message": saved_msgs[1]}
            return resp
        return _mock_mentor_api(method, url, **kwargs)

    with patch("frontend.utils.api_client.requests.request", side_effect=_tutor_router):
        at = AppTest.from_file(APP_PATH, default_timeout=25)
        at.session_state["access_token"] = "jwt-token"
        at.session_state["current_student"] = SAMPLE_STUDENT
        at.session_state["active_page"] = "AI Tutor"
        at.run()
        assert not at.exception
        assert len(at.chat_input) == 1

        at.chat_input[0].set_value("What is recursion?").run()
        assert not at.exception
        assert at.session_state["active_conversation_id"] == 99
        all_md = "\n".join(m.value for m in at.markdown)
        assert "What is recursion?" in all_md
        assert "base case" in all_md
