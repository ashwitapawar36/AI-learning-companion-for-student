"""Streamlit frontend entry point for the AI Learning Companion."""

import importlib
import streamlit as st

from frontend.components.ui_helpers import (
    clear_auth_session,
    init_session_state,
    inject_theme_css,
    is_authenticated,
    navigate_to,
)
from frontend.utils.api_client import logout_student

_PAGE_RENDERERS: dict[str, tuple[str, str]] = {
    "Dashboard": ("frontend.pages.dashboard_page", "render_dashboard_page"),
    "AI Mentor": ("frontend.pages.ai_mentor_page", "render_ai_mentor_page"),
    "Login": ("frontend.pages.login_page", "render_login_page"),
    "Register": ("frontend.pages.register_page", "render_register_page"),
    "Profile Management": ("frontend.pages.profile_page", "render_profile_page"),
    "Learning Profile": ("frontend.pages.learning_profile_page", "render_learning_profile_page"),
    "Take Assessment": ("frontend.pages.assessment_page", "render_assessment_page"),
    "Assessment Results": ("frontend.pages.assessment_results_page", "render_assessment_results_page"),
    "Assessment History": ("frontend.pages.assessment_history_page", "render_assessment_history_page"),
    "My Performance": ("frontend.pages.performance_page", "render_performance_page"),
    "Personalized Recommendations": ("frontend.pages.recommendations_page", "render_recommendations_page"),
    "My Study Materials": ("frontend.pages.study_materials_page", "render_study_materials_page"),
    "AI Tutor": ("frontend.pages.ai_tutor_page", "render_ai_tutor_page"),
    "Chat History": ("frontend.pages.chat_history_page", "render_chat_history_page"),
    "Academic Goals": ("frontend.pages.academic_goals_page", "render_academic_goals_page"),
    "My Study Planner": ("frontend.pages.study_planner_page", "render_study_planner_page"),
    "Learning Resources": ("frontend.pages.learning_resources_page", "render_learning_resources_page"),
    "Adaptive Practice": ("frontend.pages.adaptive_practice_page", "render_adaptive_practice_page"),
    "Revision Schedule": ("frontend.pages.revision_schedule_page", "render_revision_schedule_page"),
    "Study Timer": ("frontend.pages.study_timer_page", "render_study_timer_page"),
    "Study Progress": ("frontend.pages.study_progress_page", "render_study_progress_page"),
}

_AUTH_NAV_SECTIONS: list[tuple[str, list[tuple[str, str]]]] = [
    (
        "Overview",
        [
            ("Dashboard", "🏠  Dashboard"),
            ("AI Mentor", "🧭  AI Mentor"),
        ],
    ),
    (
        "Learning",
        [
            ("AI Tutor", "🤖  AI Tutor"),
            ("My Study Materials", "📚  Study Materials"),
            ("Learning Resources", "🔗  Learning Resources"),
            ("Adaptive Practice", "⚡  Adaptive Practice"),
            ("Chat History", "💬  Chat History"),
        ],
    ),
    (
        "Planning",
        [
            ("Academic Goals", "🎯  Academic Goals"),
            ("My Study Planner", "📅  Study Planner"),
            ("Revision Schedule", "🔁  Revision Schedule"),
            ("Study Timer", "⏱️  Study Timer"),
        ],
    ),
    (
        "Performance",
        [
            ("Take Assessment", "📝  Take Assessment"),
            ("My Performance", "📊  My Performance"),
            ("Assessment History", "🗂️  Assessment History"),
            ("Study Progress", "📈  Study Progress"),
            ("Personalized Recommendations", "💡  Recommendations"),
        ],
    ),
    (
        "Account",
        [
            ("Profile Management", "👤  My Profile"),
            ("Learning Profile", "🎛️  Learning Profile"),
        ],
    ),
]

_PUBLIC_NAV_ITEMS: list[tuple[str, str]] = [
    ("Dashboard", "🏠  Home"),
    ("Login", "🔐  Login"),
    ("Register", "✨  Register"),
]

st.set_page_config(
    page_title="AI Learning Companion",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)


def _student_initials(full_name: str) -> str:
    parts = [p[0].upper() for p in (full_name or "S").split() if p]
    return "".join(parts[:2]) or "ST"


def _render_sidebar() -> str:
    """Render compact dark navy sidebar with section headings and highlighted active nav items."""
    authenticated = is_authenticated()

    pending_nav = st.session_state.pop("pending_nav", None)
    if pending_nav in _PAGE_RENDERERS:
        st.session_state["active_page"] = pending_nav

    current_page = st.session_state.get("active_page", "Dashboard")
    if current_page not in _PAGE_RENDERERS:
        current_page = "Dashboard"
        st.session_state["active_page"] = current_page

    with st.sidebar:
        st.markdown(
            """
            <div class="sidebar-brand">
                <div class="sidebar-brand-title">🎓 AI Learning Companion</div>
                <div class="sidebar-brand-sub">Personalized Study & Mentoring</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        if authenticated:
            student = st.session_state["current_student"] or {}
            full_name = student.get("full_name", "Student")
            sub_line = student.get("course_or_stream") or student.get("academic_level") or student.get("email", "")
            initials = _student_initials(full_name)
            st.markdown(
                f"""
                <div class="sidebar-profile-card">
                    <div class="sidebar-avatar">{initials}</div>
                    <div class="sidebar-user-meta">
                        <div class="sidebar-user-name">{full_name}</div>
                        <div class="sidebar-user-sub">{sub_line}</div>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            active_nav_match = "Assessment History" if current_page == "Assessment Results" else current_page

            for section_title, items in _AUTH_NAV_SECTIONS:
                st.markdown(f"<div class='nav-section-heading'>{section_title}</div>", unsafe_allow_html=True)
                for page_key, nav_label in items:
                    is_active = page_key == active_nav_match
                    if st.button(
                        nav_label,
                        key=f"nav_btn_{page_key}",
                        type="primary" if is_active else "secondary",
                        use_container_width=True,
                    ):
                        if current_page != page_key:
                            st.session_state["active_page"] = page_key
                            st.rerun()

            st.divider()
            if st.button("🚪  Logout", use_container_width=True, key="sidebar_logout_btn", type="secondary"):
                token = st.session_state.get("access_token")
                if token:
                    logout_student(token)
                clear_auth_session("You have been logged out securely.")
                navigate_to("Login")
                st.rerun()
        else:
            st.markdown("<div class='nav-section-heading'>Navigation</div>", unsafe_allow_html=True)
            for page_key, nav_label in _PUBLIC_NAV_ITEMS:
                is_active = page_key == current_page
                if st.button(
                    nav_label,
                    key=f"nav_btn_{page_key}",
                    type="primary" if is_active else "secondary",
                    use_container_width=True,
                ):
                    if current_page != page_key:
                        st.session_state["active_page"] = page_key
                        st.rerun()

    return st.session_state.get("active_page", "Dashboard")


def main() -> None:
    """Run the Streamlit application."""
    init_session_state()
    inject_theme_css()
    selected_page = _render_sidebar()

    mod_name, fn_name = _PAGE_RENDERERS.get(selected_page, _PAGE_RENDERERS["Dashboard"])
    getattr(importlib.import_module(mod_name), fn_name)()


if __name__ == "__main__":
    main()
