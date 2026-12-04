"""Shared Streamlit modern educational SaaS styling, session state, and helper widgets."""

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

# Retained as empty list for backward compatibility; all modules including AI Mentor are active.
PLANNED_FEATURES: list[tuple[str, str, str]] = []


def inject_theme_css() -> None:
    """Apply clean, responsive educational SaaS theme styling across all pages."""
    st.markdown(
        """
        <style>
        .stApp {
            background-color: #F8FAFC;
        }
        .block-container {
            padding-top: 1.5rem;
            padding-bottom: 2.5rem;
            max-width: 1220px;
        }
        section[data-testid="stSidebar"] {
            background-color: #FFFFFF;
            border-right: 1px solid #E2E8F0;
        }
        .hero-card {
            background: linear-gradient(135deg, #EEF2FF 0%, #E0F2FE 55%, #F0FDFA 100%);
            border: 1px solid #C7D2FE;
            border-radius: 14px;
            padding: 1.75rem 2rem;
            margin-bottom: 1.25rem;
            box-shadow: 0 4px 16px rgba(79, 70, 229, 0.06);
        }
        .hero-title {
            color: #1E1B4B;
            font-size: 2rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            margin: 0 0 0.45rem 0;
        }
        .hero-subtitle {
            color: #334155;
            font-size: 1.02rem;
            margin: 0;
            line-height: 1.55;
        }
        .feature-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 3px solid #4F46E5;
            border-radius: 12px;
            padding: 1.1rem 1.25rem;
            margin-bottom: 0.85rem;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
        }
        .feature-title {
            color: #0F172A;
            font-weight: 600;
            font-size: 1.02rem;
            margin-bottom: 0.3rem;
        }
        .feature-desc {
            color: #475569;
            font-size: 0.9rem;
            margin: 0;
            line-height: 1.45;
        }
        .rec-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #4F46E5;
            border-radius: 10px;
            padding: 1rem 1.2rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
        }
        .kpi-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.95rem 1.1rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        .kpi-label {
            color: #64748B;
            font-size: 0.8rem;
            font-weight: 600;
            text-transform: uppercase;
            letter-spacing: 0.03em;
            margin-bottom: 0.2rem;
        }
        .kpi-value {
            color: #0F172A;
            font-size: 1.45rem;
            font-weight: 700;
            margin: 0;
        }
        .kpi-note {
            color: #475569;
            font-size: 0.8rem;
            margin-top: 0.2rem;
        }
        .pill {
            display: inline-block;
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            margin-right: 0.35rem;
        }
        .pill-indigo { background: #EEF2FF; color: #4338CA; }
        .pill-teal { background: #CCFBF1; color: #0F766E; }
        .pill-amber { background: #FEF3C7; color: #B45309; }
        .pill-rose { background: #FFE4E6; color: #BE123C; }
        .pill-slate { background: #F1F5F9; color: #475569; }
        .auth-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 14px;
            padding: 1.5rem 1.75rem;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.05);
            margin-bottom: 1rem;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )


def init_session_state() -> None:
    """Initialize authentication, navigation, and workspace keys in session state."""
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
        "mentor_summary_cache": None,
        "tutor_is_generating": False,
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
    """Clear active authentication and transient workflow state after logout or expiry."""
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
    st.session_state["mentor_summary_cache"] = None
    st.session_state["tutor_is_generating"] = False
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
    """Render a compact technical status area verifying FastAPI and PostgreSQL health."""
    with st.expander("System Status", expanded=False):
        backend_health = fetch_endpoint("/health")
        db_health = (
            fetch_endpoint("/health/database")
            if backend_health["reachable"]
            else {
                "reachable": False,
                "ok": False,
                "status_code": None,
                "data": {},
                "error": "Backend unavailable.",
            }
        )
        col_api, col_db = st.columns(2)
        with col_api:
            if backend_health["reachable"] and backend_health["ok"]:
                app_label = backend_health["data"].get("application", "AI Learning Companion")
                st.success(f"API Ready — `{app_label}` (HTTP {backend_health['status_code']})")
            elif backend_health["reachable"]:
                st.warning(f"API HTTP {backend_health['status_code']}")
            else:
                st.error(backend_health["error"] or "Backend unavailable.")
        with col_db:
            if not backend_health["reachable"]:
                st.warning("Database status unavailable while API is offline.")
            elif db_health["reachable"] and db_health["ok"]:
                detail = db_health["data"].get("detail", "Database connection successful.")
                st.success(f"PostgreSQL — {detail}")
            else:
                detail = db_health["data"].get("detail") or db_health["error"] or "Database unavailable."
                st.error(f"Database unavailable — {detail}")
