"""Isolated Streamlit AppTest checks for Phase 1 registration, login, dashboard, and profile pages."""

from pathlib import Path
from unittest.mock import MagicMock, patch

from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parent.parent / "frontend" / "app.py"

SAMPLE_STUDENT = {
    "id": 1,
    "full_name": "Aarav Sharma",
    "email": "aarav@example.edu",
    "academic_level": "Undergraduate - Year 2",
    "course_or_stream": "Computer Science",
    "learning_preferences": {"needs_worked_examples": True, "prefer_short_summaries": False},
    "account_status": "active",
    "profile": {
        "id": 1,
        "student_id": 1,
        "bio": "Focused on algorithms and databases.",
        "preferred_learning_style": "Step-by-Step",
        "preferred_explanation_difficulty": "intermediate",
        "daily_study_goal": 90,
        "areas_of_interest": ["Algorithms", "Databases"],
    },
}


def _mock_http_response(method: str, url: str, **_: object) -> MagicMock:
    resp = MagicMock()
    resp.ok = True
    resp.status_code = 200
    if url.endswith("/health"):
        resp.json.return_value = {"status": "ok", "application": "AI Learning Companion"}
    elif url.endswith("/health/database"):
        resp.json.return_value = {"status": "ok", "detail": "Database connection successful."}
    elif url.endswith("/api/auth/me") or url.endswith("/api/students/profile"):
        resp.json.return_value = SAMPLE_STUDENT
    elif url.endswith("/api/auth/logout"):
        resp.json.return_value = {"message": "Logged out successfully.", "detail": "Token revoked."}
    else:
        resp.json.return_value = {}
    return resp


def test_unauthenticated_dashboard_and_auth_pages() -> None:
    """Landing dashboard renders health checks; Login and Register pages render all fields."""
    with patch("frontend.utils.api_client.requests.request", side_effect=_mock_http_response):
        at = AppTest.from_file(APP_PATH, default_timeout=10).run()
        assert not at.exception
        assert len(at.success) == 2

        next(b for b in at.sidebar.button if b.key == "nav_btn_Login").click().run()
        assert not at.exception
        assert [ti.label for ti in at.text_input] == ["Email", "Password"]

        next(b for b in at.sidebar.button if b.key == "nav_btn_Register").click().run()
        assert not at.exception
        assert [ti.label for ti in at.text_input] == [
            "Full name",
            "Email",
            "Password",
            "Confirm password",
            "Course / stream",
        ]
        assert [sb.label for sb in at.selectbox] == ["Academic level"]


def test_protected_profile_page_blocks_unauthenticated_access() -> None:
    """Profile management page warns and blocks editing when not signed in."""
    at = AppTest.from_file(APP_PATH, default_timeout=10)
    at.session_state["active_page"] = "Profile Management"
    at.run()
    assert not at.exception
    assert any("Authentication required" in w.value for w in at.warning)
    assert len(at.text_input) == 0


def test_authenticated_dashboard_profile_and_logout() -> None:
    """Signed-in student sees personalized dashboard, profile page, and logout invalidation."""
    with patch("frontend.utils.api_client.requests.request", side_effect=_mock_http_response) as mock_req:
        at = AppTest.from_file(APP_PATH, default_timeout=10)
        at.session_state["access_token"] = "mock.jwt.token"
        at.session_state["current_student"] = SAMPLE_STUDENT
        at.run()

        assert not at.exception
        assert any("Aarav Sharma" in m.value for m in at.markdown)

        next(b for b in at.sidebar.button if b.key == "nav_btn_Profile Management").click().run()
        assert not at.exception
        assert any("Profile Management" in t.value for t in at.title)
        assert [sb.label for sb in at.selectbox] == [
            "Academic level",
            "Preferred learning style",
            "Preferred explanation difficulty",
        ]

        logout_btn = next(b for b in at.sidebar.button if "Logout" in b.label)
        logout_btn.click().run()
        assert not at.exception
        assert any(call.kwargs.get("url", "").endswith("/api/auth/logout") for call in mock_req.call_args_list)
        assert at.session_state["access_token"] is None
        assert at.session_state["current_student"] is None
