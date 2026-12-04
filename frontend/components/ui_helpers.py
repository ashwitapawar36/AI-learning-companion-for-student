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
    """Apply cohesive educational SaaS theme styling across the dark sidebar and light workspace."""
    st.markdown(
        """
        <style>
        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
        }
        .stApp {
            background-color: #F8FAFC;
            color: #0F172A;
        }
        .block-container {
            padding-top: 1.4rem;
            padding-bottom: 2.5rem;
            max-width: 1200px;
        }
        h1, h2, h3, h4 {
            color: #0F172A !important;
            letter-spacing: -0.015em;
        }
        /* Dark Navy Sidebar */
        section[data-testid="stSidebar"] {
            background-color: #0F172A;
            border-right: 1px solid #1E293B;
        }
        section[data-testid="stSidebar"] > div:first-child {
            padding-top: 1rem;
            padding-bottom: 1rem;
        }
        section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {
            gap: 0.2rem;
        }
        section[data-testid="stSidebar"] hr {
            border-color: rgba(148, 163, 184, 0.18);
            margin: 0.55rem 0;
        }
        .sidebar-brand {
            padding: 0.25rem 0.25rem 0.45rem 0.25rem;
        }
        .sidebar-brand-title {
            color: #F8FAFC;
            font-size: 1.06rem;
            font-weight: 700;
            letter-spacing: -0.01em;
            line-height: 1.25;
        }
        .sidebar-brand-sub {
            color: #94A3B8;
            font-size: 0.76rem;
            margin-top: 0.15rem;
        }
        .sidebar-profile-card {
            background: rgba(30, 41, 59, 0.9);
            border: 1px solid rgba(148, 163, 184, 0.2);
            border-radius: 10px;
            padding: 0.55rem 0.7rem;
            display: flex;
            align-items: center;
            gap: 0.6rem;
            margin: 0.25rem 0 0.35rem 0;
        }
        .sidebar-avatar {
            width: 32px;
            height: 32px;
            border-radius: 999px;
            background: linear-gradient(135deg, #4F46E5, #7C3AED);
            color: #FFFFFF;
            font-weight: 700;
            font-size: 0.8rem;
            display: flex;
            align-items: center;
            justify-content: center;
            flex-shrink: 0;
        }
        .sidebar-user-meta {
            min-width: 0;
            overflow: hidden;
        }
        .sidebar-user-name {
            color: #F8FAFC;
            font-size: 0.84rem;
            font-weight: 600;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .sidebar-user-sub {
            color: #94A3B8;
            font-size: 0.72rem;
            white-space: nowrap;
            overflow: hidden;
            text-overflow: ellipsis;
        }
        .nav-section-heading {
            color: #94A3B8;
            font-size: 0.68rem;
            font-weight: 700;
            text-transform: uppercase;
            letter-spacing: 0.08em;
            padding: 0.55rem 0.35rem 0.15rem 0.35rem;
            margin: 0;
        }
        /* Clean Sidebar Navigation Buttons */
        section[data-testid="stSidebar"] .stButton > button {
            justify-content: flex-start !important;
            text-align: left !important;
            padding: 0.42rem 0.72rem !important;
            min-height: 2.1rem !important;
            border-radius: 8px !important;
            font-size: 0.87rem !important;
            font-weight: 500 !important;
            transition: background-color 0.15s ease, color 0.15s ease;
        }
        section[data-testid="stSidebar"] .stButton > button[kind="secondary"] {
            background-color: transparent !important;
            color: #CBD5E1 !important;
            border: 1px solid transparent !important;
            box-shadow: none !important;
        }
        section[data-testid="stSidebar"] .stButton > button[kind="secondary"]:hover {
            background-color: #1E293B !important;
            color: #FFFFFF !important;
            border-color: rgba(148, 163, 184, 0.2) !important;
        }
        section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
            background: linear-gradient(135deg, #4F46E5 0%, #6366F1 100%) !important;
            color: #FFFFFF !important;
            border: 1px solid rgba(165, 180, 252, 0.35) !important;
            font-weight: 600 !important;
            box-shadow: 0 2px 10px rgba(79, 70, 229, 0.35) !important;
        }
        /* Workspace Buttons & Controls */
        section.main .stButton > button[kind="primary"],
        [data-testid="stFormSubmitButton"] button[kind="primaryFormSubmit"] {
            background-color: #4F46E5 !important;
            border-color: #4F46E5 !important;
            color: #FFFFFF !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }
        section.main .stButton > button[kind="primary"]:hover,
        [data-testid="stFormSubmitButton"] button[kind="primaryFormSubmit"]:hover {
            background-color: #4338CA !important;
            border-color: #4338CA !important;
        }
        section.main .stButton > button[kind="secondary"] {
            background-color: #FFFFFF !important;
            color: #1E293B !important;
            border: 1px solid #CBD5E1 !important;
            border-radius: 8px !important;
            font-weight: 500 !important;
        }
        section.main .stButton > button[kind="secondary"]:hover {
            border-color: #6366F1 !important;
            color: #4338CA !important;
            background-color: #EEF2FF !important;
        }
        /* Metric & Container Cards */
        [data-testid="stMetric"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.04);
        }
        [data-testid="stMetricLabel"] {
            color: #475569 !important;
            font-weight: 600 !important;
        }
        [data-testid="stMetricValue"] {
            color: #0F172A !important;
        }
        [data-testid="stVerticalBlockBorderWrapper"] {
            background-color: #FFFFFF;
            border-radius: 12px !important;
            border-color: #E2E8F0 !important;
        }
        [data-testid="stExpander"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0 !important;
            border-radius: 10px !important;
        }
        /* Modern Page Header & Hero Banner */
        .page-header-box {
            margin-bottom: 1rem;
            padding-bottom: 0.65rem;
            border-bottom: 1px solid #E2E8F0;
        }
        .page-header-title {
            color: #0F172A;
            font-size: 1.65rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            margin: 0 0 0.2rem 0;
            line-height: 1.25;
        }
        .page-header-sub {
            color: #475569;
            font-size: 0.94rem;
            margin: 0;
            line-height: 1.45;
        }
        .hero-card {
            background: linear-gradient(135deg, #EEF2FF 0%, #F5F3FF 52%, #F0FDFA 100%);
            border: 1px solid #C7D2FE;
            border-radius: 14px;
            padding: 1.5rem 1.75rem;
            margin-bottom: 1rem;
            box-shadow: 0 4px 16px rgba(79, 70, 229, 0.07);
        }
        .hero-title {
            color: #1E1B4B;
            font-size: 1.85rem;
            font-weight: 700;
            letter-spacing: -0.02em;
            margin: 0 0 0.4rem 0;
        }
        .hero-subtitle {
            color: #334155;
            font-size: 0.98rem;
            margin: 0;
            line-height: 1.55;
        }
        .feature-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 3px solid #4F46E5;
            border-radius: 12px;
            padding: 1.05rem 1.2rem;
            margin-bottom: 0.85rem;
            box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
        }
        .feature-title {
            color: #0F172A;
            font-weight: 600;
            font-size: 1rem;
            margin-bottom: 0.25rem;
        }
        .feature-desc {
            color: #475569;
            font-size: 0.88rem;
            margin: 0;
            line-height: 1.45;
        }
        .rec-card {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #4F46E5;
            border-radius: 10px;
            padding: 0.95rem 1.15rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
        }
        /* Chat Message Styling */
        [data-testid="stChatMessage"] {
            background-color: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            margin-bottom: 0.65rem;
            box-shadow: 0 1px 3px rgba(15, 23, 42, 0.03);
        }
        .pill {
            display: inline-block;
            font-size: 0.74rem;
            font-weight: 600;
            padding: 0.16rem 0.55rem;
            border-radius: 999px;
            margin-right: 0.35rem;
        }
        .pill-indigo { background: #EEF2FF; color: #4338CA; }
        .pill-violet { background: #F5F3FF; color: #6D28D9; }
        .pill-teal { background: #CCFBF1; color: #0F766E; }
        .pill-amber { background: #FEF3C7; color: #B45309; }
        .pill-rose { background: #FFE4E6; color: #BE123C; }
        .pill-slate { background: #F1F5F9; color: #475569; }
        </style>
        """,
        unsafe_allow_html=True,
    )


def render_page_header(title: str, subtitle: str = "", badge: str | None = None) -> None:
    """Render a consistent modern page title and subtle subtitle block."""
    badge_html = f"<span class='pill pill-indigo'>{badge}</span> " if badge else ""
    sub_html = f"<p class='page-header-sub'>{badge_html}{subtitle}</p>" if (subtitle or badge) else ""
    st.markdown(
        f"""
        <div class="page-header-box">
            <div class="page-header-title">{title}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_empty_state(
    title: str,
    description: str,
    action_label: str | None = None,
    target_page: str | None = None,
    key: str = "empty_action_btn",
) -> None:
    """Render an accessible empty state card with an optional navigation action."""
    with st.container(border=True):
        st.markdown(f"**{title}**")
        st.caption(description)
        if action_label and target_page:
            if st.button(action_label, type="primary", key=key):
                navigate_to(target_page)
                st.rerun()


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
