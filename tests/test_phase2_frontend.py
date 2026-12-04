"""Isolated Streamlit AppTest checks for Phase 2 pages, charts, assessment flow, and auth guards."""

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
    "learning_preferences": {"needs_worked_examples": True, "prefer_short_summaries": False},
    "account_status": "active",
    "profile": {
        "id": 1,
        "student_id": 1,
        "bio": "Focused on Python and DBMS.",
        "preferred_learning_style": "Step-by-Step",
        "preferred_explanation_difficulty": "intermediate",
        "daily_study_goal": 60,
        "areas_of_interest": ["Python", "SQL"],
        "subjects_studied": ["Python Programming"],
        "learning_objectives": "Build strong fundamentals.",
        "preferred_learning_language": "English",
        "self_assessed_knowledge_level": "Intermediate",
        "difficult_subjects": ["Mathematics"],
        "difficult_topics": ["Eigenvalues"],
        "preferred_learning_pace": "moderate",
        "academic_goals": "Ace semester exams.",
    },
}

SAMPLE_LEARNING_PROFILE = {
    **SAMPLE_STUDENT["profile"],
    "student_id": 1,
    "full_name": "Neha Verma",
    "email": "neha@example.edu",
    "academic_level": "Undergraduate - Year 2",
    "course_or_stream": "Computer Science",
    "learning_preferences": SAMPLE_STUDENT["learning_preferences"],
    "profile_completion_percentage": 100,
    "missing_profile_fields": [],
    "updated_at": "2026-12-04T12:00:00Z",
}

SAMPLE_PERF_WITH_DATA = {
    "has_assessments": True,
    "total_assessments_completed": 2,
    "total_questions_answered": 10,
    "correct_answer_percentage": 80.0,
    "incorrect_answer_percentage": 20.0,
    "overall_average_score": 80.0,
    "latest_assessment_score": 85.0,
    "self_assessed_knowledge_level": "Intermediate",
    "assessment_derived_knowledge_level": "Proficient",
    "evidence_status": "Established",
    "strong_topics": ["Variables, Data Types, and Control Flow"],
    "weak_topics": [],
    "topics_requiring_revision": ["SQL Queries and Joins"],
    "unassessed_topics_count": 13,
    "score_trend": [
        {
            "assessment_id": 1,
            "submitted_at": "2026-12-04T11:00:00Z",
            "subject_name": "Python Programming",
            "topic_name": "Variables, Data Types, and Control Flow",
            "percentage": 75.0,
            "derived_knowledge_level": "Proficient",
        },
        {
            "assessment_id": 2,
            "submitted_at": "2026-12-04T12:00:00Z",
            "subject_name": "Database Management Systems",
            "topic_name": "SQL Queries and Joins",
            "percentage": 85.0,
            "derived_knowledge_level": "Proficient",
        },
    ],
    "subject_performance": [
        {
            "subject_id": 1,
            "subject_name": "Python Programming",
            "assessments_completed": 1,
            "questions_attempted": 5,
            "correct_answers": 4,
            "accuracy_percentage": 80.0,
            "average_score_percentage": 75.0,
            "derived_knowledge_level": "Proficient",
        }
    ],
    "topic_performance": [
        {
            "topic_id": 1,
            "topic_name": "Variables, Data Types, and Control Flow",
            "subject_id": 1,
            "subject_name": "Python Programming",
            "questions_attempted": 5,
            "correct_answers": 4,
            "accuracy_percentage": 80.0,
            "status": "Strong",
            "evidence_strength": "Established",
        }
    ],
    "difficulty_performance": [
        {"difficulty_level": "Beginner", "questions_attempted": 10, "correct_answers": 8, "accuracy_percentage": 80.0}
    ],
}

SAMPLE_RECS = {
    "student_id": 1,
    "self_assessed_knowledge_level": "Intermediate",
    "assessment_derived_knowledge_level": "Proficient",
    "recommended_difficulty": "Advanced",
    "recommended_daily_study_minutes": 60,
    "evidence_status": "Established",
    "adaptive_summary": "Consistent performance (80.0% average).",
    "next_suggested_activity": "Attempt an Advanced assessment.",
    "recommendations": [
        {
            "id": 1,
            "category": "next_topic",
            "title": "Next Topic to Learn: Functions, Scope, and Data Structures",
            "description": "Explore Functions, Scope, and Data Structures next.",
            "reason": "Prerequisites are satisfied.",
            "subject_id": 1,
            "topic_id": 2,
            "subject_name": "Python Programming",
            "topic_name": "Functions, Scope, and Data Structures",
            "priority_level": "medium",
            "suggested_difficulty": "Advanced",
            "created_at": "2026-12-04T12:00:00Z",
        }
    ],
}

SAMPLE_SUBJECTS = [
    {
        "id": 1,
        "name": "Python Programming",
        "description": "Core Python curriculum.",
        "academic_level": "Undergraduate",
        "is_demo": True,
        "is_active": True,
        "topic_count": 3,
        "question_count": 45,
    }
]

SAMPLE_TOPICS = {
    "subject": SAMPLE_SUBJECTS[0],
    "topics": [
        {
            "id": 1,
            "subject_id": 1,
            "name": "Variables, Data Types, and Control Flow",
            "description": "Variables and loops.",
            "difficulty_level": "Beginner",
            "sequence_order": 1,
            "prerequisite_topic_ids": [],
            "prerequisite_topic_names": [],
            "is_active": True,
            "question_counts": {"Beginner": 5, "Intermediate": 5, "Advanced": 5, "total": 15},
        }
    ],
}

SAMPLE_SESSION = {
    "assessment_id": 10,
    "student_id": 1,
    "subject_id": 1,
    "subject_name": "Python Programming",
    "topic_id": 1,
    "topic_name": "Variables, Data Types, and Control Flow",
    "difficulty_level": "Beginner",
    "requested_question_count": 1,
    "actual_question_count": 1,
    "status": "in_progress",
    "notice": None,
    "started_at": "2026-12-04T12:00:00Z",
    "submitted_at": None,
    "questions": [
        {
            "id": 101,
            "subject_id": 1,
            "topic_id": 1,
            "topic_name": "Variables, Data Types, and Control Flow",
            "difficulty_level": "Beginner",
            "marks": 1,
            "question_text": "Which Python type is immutable?",
            "options": {"A": "list", "B": "dict", "C": "tuple", "D": "set"},
        }
    ],
}

SAMPLE_RESULT = {
    "assessment_id": 10,
    "student_id": 1,
    "subject_id": 1,
    "subject_name": "Python Programming",
    "topic_id": 1,
    "topic_name": "Variables, Data Types, and Control Flow",
    "difficulty_level": "Beginner",
    "status": "completed",
    "total_questions": 1,
    "answered_questions": 1,
    "unanswered_questions": 0,
    "correct_count": 1,
    "incorrect_count": 0,
    "earned_marks": 1,
    "total_marks": 1,
    "percentage": 100.0,
    "derived_knowledge_level": "Advanced",
    "evidence_strength": "Provisional",
    "feedback_summary": "You scored 100.0% (1/1 correct).",
    "feedback_source": "deterministic",
    "submitted_at": "2026-12-04T12:05:00Z",
    "question_reviews": [
        {
            "question_id": 101,
            "topic_name": "Variables, Data Types, and Control Flow",
            "difficulty_level": "Beginner",
            "question_text": "Which Python type is immutable?",
            "options": {"A": "list", "B": "dict", "C": "tuple", "D": "set"},
            "selected_option": "C",
            "correct_option": "C",
            "is_correct": True,
            "marks_awarded": 1,
            "marks_possible": 1,
            "explanation": "Tuples cannot be modified after creation.",
        }
    ],
}


def _build_mock_router(empty_perf: bool = False):
    def _mock(method: str, url: str, **_: object) -> MagicMock:
        resp = MagicMock()
        resp.ok = True
        resp.status_code = 200
        if url.endswith("/health"):
            resp.json.return_value = {"status": "ok", "application": "AI Learning Companion"}
        elif url.endswith("/health/database"):
            resp.json.return_value = {"status": "ok", "detail": "Database connection successful."}
        elif url.endswith("/api/auth/me") or url.endswith("/api/students/profile"):
            resp.json.return_value = SAMPLE_STUDENT
        elif url.endswith("/api/learning/profile"):
            resp.json.return_value = SAMPLE_LEARNING_PROFILE
        elif url.endswith("/api/learning/performance"):
            resp.json.return_value = (
                {
                    "has_assessments": False,
                    "total_assessments_completed": 0,
                    "total_questions_answered": 0,
                    "self_assessed_knowledge_level": "Intermediate",
                    "assessment_derived_knowledge_level": None,
                    "evidence_status": "Insufficient",
                    "strong_topics": [],
                    "weak_topics": [],
                    "topics_requiring_revision": [],
                    "unassessed_topics_count": 15,
                    "score_trend": [],
                    "subject_performance": [],
                    "topic_performance": [],
                    "difficulty_performance": [],
                }
                if empty_perf
                else SAMPLE_PERF_WITH_DATA
            )
        elif url.endswith("/api/learning/recommendations"):
            resp.json.return_value = SAMPLE_RECS
        elif url.endswith("/api/assessments/history"):
            resp.json.return_value = [] if empty_perf else [
                {
                    "assessment_id": 10,
                    "subject_id": 1,
                    "subject_name": "Python Programming",
                    "topic_id": 1,
                    "topic_name": "Variables, Data Types, and Control Flow",
                    "difficulty_level": "Beginner",
                    "status": "completed",
                    "total_questions": 1,
                    "correct_count": 1,
                    "earned_marks": 1,
                    "total_marks": 1,
                    "percentage": 100.0,
                    "derived_knowledge_level": "Advanced",
                    "started_at": "2026-12-04T12:00:00Z",
                    "submitted_at": "2026-12-04T12:05:00Z",
                }
            ]
        elif url.endswith("/api/subjects"):
            resp.json.return_value = SAMPLE_SUBJECTS
        elif "/api/subjects/" in url and url.endswith("/topics"):
            resp.json.return_value = SAMPLE_TOPICS
        elif url.endswith("/api/assessments/start"):
            resp.status_code = 201
            resp.json.return_value = SAMPLE_SESSION
        elif url.endswith("/submit") or url.endswith("/results"):
            resp.json.return_value = SAMPLE_RESULT
        elif url.endswith("/api/auth/logout"):
            resp.json.return_value = {"message": "Logged out successfully."}
        else:
            resp.json.return_value = {}
        return resp

    return _mock


def test_phase2_protected_pages_require_authentication() -> None:
    """Unauthenticated users cannot open Phase 2 protected pages."""
    for page_name in (
        "Learning Profile",
        "Take Assessment",
        "Assessment History",
        "My Performance",
        "Personalized Recommendations",
    ):
        at = AppTest.from_file(APP_PATH, default_timeout=10)
        at.session_state["active_page"] = page_name
        at.run()
        assert not at.exception
        assert any("Authentication required" in w.value for w in at.warning)


def test_phase2_empty_state_dashboard_and_performance() -> None:
    """New student with zero assessments sees honest empty states rather than fabricated numbers."""
    with patch("frontend.utils.api_client.requests.request", side_effect=_build_mock_router(empty_perf=True)):
        at = AppTest.from_file(APP_PATH, default_timeout=10)
        at.session_state["access_token"] = "tok"
        at.session_state["current_student"] = SAMPLE_STUDENT
        at.run()
        assert not at.exception
        assert any("No diagnostic assessments completed yet" in i.value for i in at.info)

        next(b for b in at.sidebar.button if b.key == "nav_btn_My Performance").click().run()
        assert not at.exception
        assert any("Not yet assessed" in str(m.value) for m in at.metric)


def test_phase2_learning_profile_assessment_results_and_recommendations_pages() -> None:
    """Authenticated student can navigate Learning Profile, Take Assessment, submit with confirmation, and view Results/Recommendations."""
    with patch("frontend.utils.api_client.requests.request", side_effect=_build_mock_router(empty_perf=False)):
        at = AppTest.from_file(APP_PATH, default_timeout=10)
        at.session_state["access_token"] = "tok"
        at.session_state["current_student"] = SAMPLE_STUDENT
        at.run()
        assert not at.exception

        # Learning Profile page
        next(b for b in at.sidebar.button if b.key == "nav_btn_Learning Profile").click().run()
        assert not at.exception
        assert any("100%" in str(m.value) for m in at.metric)

        # Take Assessment -> Start -> Confirm -> Submit -> Assessment Results
        next(b for b in at.sidebar.button if b.key == "nav_btn_Take Assessment").click().run()
        assert not at.exception
        start_btn = next(b for b in at.button if b.label == "Start Assessment")
        start_btn.click().run()
        assert not at.exception
        assert any("Active Diagnostic Assessment" in t.value for t in at.title)

        # Submit disabled until confirmation checkbox checked
        submit_btn = next(b for b in at.button if b.label == "Submit Assessment")
        assert submit_btn.disabled is True

        at.checkbox[0].check().run()
        submit_btn = next(b for b in at.button if b.label == "Submit Assessment")
        assert submit_btn.disabled is False
        submit_btn.click().run()
        assert not at.exception
        assert any("Assessment Results" in t.value for t in at.title)
        assert any("100.0%" in str(m.value) for m in at.metric)

        # Personalized Recommendations & Assessment History
        next(b for b in at.sidebar.button if b.key == "nav_btn_Personalized Recommendations").click().run()
        assert not at.exception
        assert any("Personalized Recommendations" in t.value for t in at.title)

        next(b for b in at.sidebar.button if b.key == "nav_btn_Assessment History").click().run()
        assert not at.exception
        assert any("Assessment History" in t.value for t in at.title)
