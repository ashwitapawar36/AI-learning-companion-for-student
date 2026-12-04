"""Isolated Streamlit AppTest checks for Phase 4 pages and Dashboard integration."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "frontend" / "app.py"

SAMPLE_STUDENT = {
    "id": 1,
    "full_name": "Meera Iyer",
    "email": "meera@example.edu",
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

PHASE4_PAGES = [
    "Academic Goals",
    "My Study Planner",
    "Learning Resources",
    "Adaptive Practice",
    "Revision Schedule",
    "Study Timer",
    "Study Progress",
]


def _mock_phase4_api(method: str, url: str, **_: object) -> MagicMock:
    resp = MagicMock()
    resp.ok = True
    resp.status_code = 200
    if url.endswith("/health"):
        resp.json.return_value = {"status": "ok", "application": "AI Learning Companion"}
    elif url.endswith("/health/database"):
        resp.json.return_value = {"status": "ok", "detail": "Database connection successful."}
    elif url.endswith("/api/auth/me") or url.endswith("/api/students/profile"):
        resp.json.return_value = SAMPLE_STUDENT
    elif url.endswith("/api/learning-profile"):
        resp.json.return_value = {
            "learning_style": "Step-by-Step",
            "learning_pace": "moderate",
            "self_assessed_level": "Intermediate",
            "derived_knowledge_level": "Intermediate",
            "daily_study_goal": 60,
            "areas_of_interest": ["Python"],
            "subjects_studied": ["Python Programming"],
            "assessment_count": 1,
        }
    elif url.endswith("/api/performance/overview"):
        resp.json.return_value = {
            "total_assessments": 1,
            "average_score": 65.0,
            "strongest_topics": [],
            "weakest_topics": [{"topic_id": 1, "topic_name": "Decorators", "subject_name": "Python Programming", "accuracy": 40.0}],
            "subject_scores": [],
            "topic_mastery": [],
            "score_trend": [],
        }
    elif url.endswith("/api/subjects"):
        resp.json.return_value = [{"id": 1, "name": "Python Programming", "description": "Core Python", "topics": []}]
    elif "/topics" in url:
        resp.json.return_value = [{"id": 1, "subject_id": 1, "name": "Decorators", "description": "Wrappers"}]
    elif url.endswith("/api/recommendations"):
        resp.json.return_value = {"recommendations": []}
    elif url.endswith("/api/assessments/history"):
        resp.json.return_value = []
    elif url.endswith("/api/documents"):
        resp.json.return_value = {"documents": [], "total_count": 0}
    elif url.endswith("/api/tutor/status"):
        resp.json.return_value = {"ollama_reachable": False, "model_available": False, "model_name": "qwen2.5:3b"}
    elif url.endswith("/api/tutor/interactions/summary"):
        resp.json.return_value = {"total_conversations": 0, "total_student_questions": 0, "recent_topics": []}
    elif url.endswith("/api/conversations"):
        resp.json.return_value = {"conversations": [], "total_count": 0}
    elif "/api/goals" in url:
        resp.json.return_value = {
            "goals": [
                {
                    "id": 1,
                    "student_id": 1,
                    "title": "Master Decorators",
                    "description": "Reach mastery in decorators",
                    "category": "complete_topic",
                    "subject_id": 1,
                    "subject_name": "Python Programming",
                    "topic_id": 1,
                    "topic_name": "Decorators",
                    "target_date": "2026-12-20",
                    "target_score": 80.0,
                    "target_minutes": None,
                    "priority": "high",
                    "status": "active",
                    "progress_percentage": 40.0,
                    "progress_source": "auto_calculated",
                    "progress_explanation": "Based on latest assessment accuracy",
                    "manual_completed": False,
                    "created_at": "2026-12-04T12:00:00Z",
                    "updated_at": "2026-12-04T12:00:00Z",
                }
            ],
            "total_count": 1,
        }
    elif url.endswith("/api/study/availability"):
        resp.json.return_value = {
            "student_id": 1,
            "weekday_minutes": 60,
            "weekend_minutes": 90,
            "profile_daily_study_goal": 60,
            "available_days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
            "preferred_sessions": ["evening"],
            "max_session_minutes": 45,
            "break_minutes": 5,
            "breaks_count_toward_budget": False,
            "weekly_target_minutes": 480,
            "max_weekly_capacity_minutes": 480,
            "exam_dates": [],
            "unavailable_dates": [],
            "timezone_name": "Asia/Kolkata",
            "updated_at": "2026-12-04T12:00:00Z",
        }
    elif url.endswith("/api/study-plans/today"):
        resp.json.return_value = {
            "today_date": "2026-12-04",
            "available_minutes_today": 60,
            "planned_minutes_today": 45,
            "completed_minutes_today": 0,
            "remaining_minutes_today": 45,
            "activities": [
                {
                    "id": 10,
                    "plan_id": 1,
                    "student_id": 1,
                    "subject_id": 1,
                    "subject_name": "Python Programming",
                    "topic_id": 1,
                    "topic_name": "Decorators",
                    "scheduled_date": "2026-12-04",
                    "slot_order": 1,
                    "activity_type": "concept_study",
                    "title": "Study Decorators",
                    "description": "Review function wrappers and @functools.wraps.",
                    "estimated_minutes": 45,
                    "priority_score": 0.82,
                    "priority_label": "high",
                    "reason": "Weak topic priority",
                    "resource_unavailable": False,
                    "status": "pending",
                    "is_manually_edited": False,
                }
            ],
            "overdue_activities": [],
        }
    elif url.endswith("/api/study-plans"):
        resp.json.return_value = {
            "plans": [
                {
                    "id": 1,
                    "plan_type": "weekly",
                    "title": "Weekly Plan",
                    "start_date": "2026-12-04",
                    "end_date": "2026-12-10",
                    "planned_total_minutes": 180,
                    "status": "active",
                    "version": 1,
                    "total_activities": 4,
                    "completed_activities": 1,
                    "missed_activities": 0,
                    "created_at": "2026-12-04T12:00:00Z",
                }
            ],
            "total_count": 1,
        }
    elif "/api/resources/recommendations" in url:
        resp.json.return_value = {
            "recommendations": [
                {
                    "id": 1,
                    "resource_id": 1,
                    "subject_id": 1,
                    "subject_name": "Python Programming",
                    "topic_id": 1,
                    "topic_name": "Decorators",
                    "document_id": None,
                    "title": "Official functools docs",
                    "source_type": "curated_verified",
                    "verification_status": "verified",
                    "difficulty_level": "Beginner",
                    "estimated_minutes": 20,
                    "priority_score": 0.9,
                    "priority_label": "high",
                    "reason": "Recommended for weak topic Decorators",
                    "source_url": "https://docs.python.org/3/library/functools.html",
                    "excerpt_preview": None,
                }
            ],
            "total_count": 1,
        }
    elif "/api/resources" in url:
        resp.json.return_value = {
            "resources": [
                {
                    "id": 1,
                    "subject_id": 1,
                    "subject_name": "Python Programming",
                    "topic_id": 1,
                    "topic_name": "Decorators",
                    "title": "Official functools docs",
                    "description": "Python official reference.",
                    "resource_type": "official_docs",
                    "difficulty_level": "Beginner",
                    "estimated_minutes": 20,
                    "source_type": "official_docs",
                    "source_url": "https://docs.python.org/3/library/functools.html",
                    "verification_status": "verified",
                    "is_active": True,
                    "is_saved": False,
                    "is_completed": False,
                }
            ],
            "total_count": 1,
        }
    elif url.endswith("/api/practice/history"):
        resp.json.return_value = {"sessions": [], "total_count": 0}
    elif url.endswith("/api/revision/due") or url.endswith("/api/revision/upcoming"):
        resp.json.return_value = {
            "due_today": [],
            "overdue": [],
            "upcoming": [],
            "daily_limit": 5,
            "advisory_note": "No overdue revisions.",
        }
    elif url.endswith("/api/revision/history"):
        resp.json.return_value = []
    elif url.endswith("/api/study-sessions/summary"):
        resp.json.return_value = {
            "today_confirmed_minutes": 25,
            "today_timer_minutes": 25,
            "today_manual_minutes": 0,
            "week_confirmed_minutes": 90,
            "weekly_target_minutes": 420,
            "daily_goal_minutes": 60,
            "active_session": None,
            "abandoned_sessions_count": 0,
            "total_sessions_completed": 2,
            "feedback_messages": ["25m recorded today via Study Timer."],
        }
    elif url.endswith("/api/study-sessions/history"):
        resp.json.return_value = []
    elif url.endswith("/api/study/progress"):
        resp.json.return_value = {
            "planned_study_minutes_week": 180,
            "completed_study_minutes_week": 90,
            "weekly_target_minutes": 420,
            "daily_goal_minutes": 60,
            "completed_study_minutes_today": 25,
            "completed_activities_count": 2,
            "pending_activities_count": 3,
            "missed_activities_count": 0,
            "active_goals_count": 1,
            "due_revisions_count": 0,
            "overdue_revisions_count": 0,
            "completed_revisions_week": 1,
            "practice_sessions_count": 1,
            "average_practice_score": 80.0,
            "saved_resources_count": 1,
            "completed_resources_count": 0,
            "daily_minutes_breakdown": [],
            "subject_time_breakdown": [],
            "feedback_messages": ["Consistent weekly study progress."],
        }
    elif url.endswith("/api/reminders"):
        resp.json.return_value = {
            "reminders": [
                {
                    "id": 1,
                    "reminder_type": "study_activity",
                    "dedup_key": "act-10",
                    "reference_type": "activity",
                    "reference_id": 10,
                    "title": "Study Decorators due today",
                    "message": "45 minutes planned.",
                    "due_at": "2026-12-04T18:00:00Z",
                    "is_overdue": False,
                    "status": "active",
                }
            ],
            "active_count": 1,
            "overdue_count": 0,
            "in_app_only_notice": "Reminders are generated in-app when active; push, SMS, and email alerts are not sent when closed.",
        }
    else:
        resp.json.return_value = {}
    return resp


def test_unauthenticated_phase4_pages_show_auth_guard() -> None:
    """All 7 Phase 4 pages block unauthenticated access cleanly."""
    for page in PHASE4_PAGES:
        at = AppTest.from_file(APP_PATH, default_timeout=25)
        at.session_state["active_page"] = page
        at.run()
        assert not at.exception, f"Exception on unauthenticated page {page}: {at.exception}"
        assert len(at.warning) >= 1


def test_authenticated_dashboard_and_all_phase4_pages_render() -> None:
    """Authenticated Dashboard and all 7 Phase 4 pages render cleanly with mocked APIs."""
    with patch("frontend.utils.api_client.requests.request", side_effect=_mock_phase4_api):
        for page in ["Dashboard"] + PHASE4_PAGES:
            at = AppTest.from_file(APP_PATH, default_timeout=25)
            at.session_state["access_token"] = "fake-jwt-token"
            at.session_state["current_student"] = SAMPLE_STUDENT
            at.session_state["active_page"] = page
            at.run()
            assert not at.exception, f"Exception on authenticated page {page}: {at.exception}"
