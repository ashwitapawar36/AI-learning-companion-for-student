"""Shared Streamlit styling, session state management, and connectivity widgets."""

from typing import Any

import streamlit as st

from frontend.utils.api_client import fetch_endpoint

ACADEMIC_LEVEL_OPTIONS = [
    "High School",
    "Undergraduate - Year 1",
    "Undergraduate - Year 2",
    "Undergraduate - Year 3",
    "Undergraduate - Year 4",
    "Postgraduate / Masters",
    "Self-Learner",
]

LEARNING_STYLE_OPTIONS = [
    "Step-by-Step",
    "Visual",
    "Example-Driven",
    "Conceptual",
    "Practice-First",
]

DIFFICULTY_OPTIONS = [
    "beginner",
    "intermediate",
    "advanced",
]

SELF_KNOWLEDGE_OPTIONS = [
    "Beginner",
    "Intermediate",
    "Proficient",
    "Advanced",
]

LEARNING_PACE_OPTIONS = [
    "slow",
    "moderate",
    "fast",
]

PREFERRED_LANGUAGE_OPTIONS = [
    "English",
    "Hindi",
    "Spanish",
    "French",
    "Other",
]

PLANNED_FEATURES = [
    (
        "AI Mentor",
        "Phase 5",
        "Proactive mentoring that anticipates learning difficulties and adapts teaching strategies.",
    ),
]


def inject_theme_css() -> None:
    """Apply consistent indigo/light theme styling across pages."""
    st.markdown(
        """
        <style>
        .block-container {
            padding-top: 1.75rem;
            padding-bottom: 2rem;
        }
        .hero-card {
            background: linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 100%);
            border: 1px solid #C7D2FE;
            border-radius: 12px;
            padding: 1.5rem 1.75rem;
            margin-bottom: 1.25rem;
        }
        .hero-title {
            color: #1E1B4B;
            font-size: 1.85rem;
            font-weight: 700;
            margin: 0 0 0.4rem 0;
        }
        .hero-subtitle {
            color: #312E81;
            font-size: 1rem;
            margin: 0;
            line-height: 1.5;
        }
        .feature-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #4F46E5;
            border-radius: 8px;
            padding: 1rem 1.25rem;
            margin-bottom: 0.75rem;
        }
        .feature-title {
            color: #0F172A;
            font-weight: 600;
            font-size: 1rem;
            margin-bottom: 0.25rem;
        }
        .feature-desc {
            color: #475569;
            font-size: 0.9rem;
            margin: 0;
        }
        .badge-planned {
            display: inline-block;
            background-color: #EEF2FF;
            color: #4338CA;
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.15rem 0.5rem;
            border-radius: 999px;
            margin-left: 0.4rem;
        }
        .rec-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 10px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.75rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    """Initialize authentication, navigation, and assessment keys in session state."""
    defaults: dict[str, Any] = {
        "access_token": None,
        "current_student": None,
        "active_page": "Dashboard",
        "auth_notice": None,
        "active_assessment": None,
        "assessment_answers": {},
        "selected_result_id": None,
        "last_assessment_result": None,
        "active_conversation_id": None,
        "preview_document_id": None,
        "tutor_feedback_sent": {},
        "active_practice_session": None,
        "practice_answers": {},
        "last_practice_result": None,
        "selected_plan_id": None,
    }
    for key, value in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = value


def is_authenticated() -> bool:
    """Return True when a student session token and profile exist."""
    return bool(st.session_state.get("access_token") and st.session_state.get("current_student"))


def set_auth_session(token: str, student: dict[str, Any]) -> None:
    """Store authenticated session token and student details."""
    st.session_state["access_token"] = token
    st.session_state["current_student"] = student


def clear_auth_session(notice: str | None = None) -> None:
    """Clear active authentication and transient assessment state after logout or expiry."""
    st.session_state["access_token"] = None
    st.session_state["current_student"] = None
    st.session_state["active_assessment"] = None
    st.session_state["assessment_answers"] = {}
    st.session_state["selected_result_id"] = None
    st.session_state["last_assessment_result"] = None
    st.session_state["active_conversation_id"] = None
    st.session_state["preview_document_id"] = None
    st.session_state["tutor_feedback_sent"] = {}
    st.session_state["active_practice_session"] = None
    st.session_state["practice_answers"] = {}
    st.session_state["last_practice_result"] = None
    st.session_state["selected_plan_id"] = None
    if notice:
        st.session_state["auth_notice"] = notice


def navigate_to(page_name: str) -> None:
    """Switch the active view cleanly before the next rerun renders widgets."""
    st.session_state["active_page"] = page_name
    st.session_state["pending_nav"] = page_name


def require_auth_guard(page_title: str) -> bool:
    """Render a consistent authorization guard when an unauthenticated user opens a protected page."""
    if is_authenticated():
        return True

    st.title(page_title)
    st.warning("Authentication required: please log in to access this feature.")
    col1, col2, _ = st.columns([1, 1.2, 3.8])
    with col1:
        if st.button("Go to Login", type="primary", use_container_width=True, key=f"guard_login_{page_title}"):
            navigate_to("Login")
            st.rerun()
    with col2:
        if st.button("Register Account", use_container_width=True, key=f"guard_reg_{page_title}"):
            navigate_to("Register")
            st.rerun()
    return False


def handle_api_auth_error(resp: dict[str, Any]) -> bool:
    """If an API call failed due to 401/403 token expiration/revocation, reset session and redirect."""
    if resp.get("reachable") and resp.get("status_code") in (401, 403):
        clear_auth_session("Your session expired or was logged out. Please sign in again.")
        navigate_to("Login")
        st.rerun()
        return True
    return False


def render_connectivity_panel() -> None:
    """Render live FastAPI and PostgreSQL connectivity status cards (Phase 0)."""
    header_col, refresh_col = st.columns([5, 1])
    with header_col:
        st.subheader("System Connectivity")
    with refresh_col:
        st.button("Refresh Status", use_container_width=True, key="refresh_connectivity_btn")

    backend_health = fetch_endpoint("/health")
    db_health = (
        fetch_endpoint("/health/database")
        if backend_health["reachable"]
        else {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": "Skipped because the FastAPI backend is not reachable.",
        }
    )

    col_api, col_db = st.columns(2)
    with col_api:
        st.markdown("#### FastAPI Backend")
        if backend_health["reachable"] and backend_health["ok"]:
            app_label = backend_health["data"].get("application", "AI Learning Companion")
            st.success(f"Connected — `{app_label}` responded with HTTP {backend_health['status_code']}.")
        elif backend_health["reachable"]:
            st.warning(f"Backend responded with HTTP {backend_health['status_code']}.")
        else:
            st.error(backend_health["error"] or "Backend unavailable.")
            st.info(
                "Start the backend in a terminal:\n\n"
                "`scripts\\start_backend.ps1` or `.venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`"
            )

    with col_db:
        st.markdown("#### PostgreSQL Database")
        if not backend_health["reachable"]:
            st.warning("Status unknown — start the FastAPI backend to verify PostgreSQL connectivity.")
        elif db_health["reachable"] and db_health["ok"]:
            detail = db_health["data"].get("detail", "Database connection successful.")
            st.success(f"Connected — {detail}")
        else:
            detail = db_health["data"].get("detail") or db_health["error"] or "Database unavailable."
            st.error(f"Unavailable (HTTP {db_health['status_code']}) — {detail}")
