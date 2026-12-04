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

st.set_page_config(
    page_title="AI Learning Companion",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

_GROUP_LABELS = {
    "Dashboard": "Overview · Dashboard",
    "AI Mentor": "Overview · AI Mentor",
    "AI Tutor": "Learning · AI Tutor",
    "My Study Materials": "Learning · My Study Materials",
    "Learning Resources": "Learning · Learning Resources",
    "Adaptive Practice": "Learning · Adaptive Practice",
    "Chat History": "Learning · Chat History",
    "Academic Goals": "Planning · Academic Goals",
    "My Study Planner": "Planning · My Study Planner",
    "Revision Schedule": "Planning · Revision Schedule",
    "Study Timer": "Planning · Study Timer",
    "Take Assessment": "Performance · Take Assessment",
    "My Performance": "Performance · My Performance",
    "Assessment History": "Performance · Assessment History",
    "Assessment Results": "Performance · Assessment Results",
    "Study Progress": "Performance · Study Progress",
    "Personalized Recommendations": "Performance · Recommendations",
    "Profile Management": "Account · My Profile",
    "Learning Profile": "Account · Learning Profile",
}


def _render_sidebar() -> str:
    """Render clean, grouped sidebar navigation without development phase clutter."""
    authenticated = is_authenticated()
    if authenticated:
        nav_options = [
            # Overview
            "Dashboard",
            "AI Mentor",
            # Learning
            "AI Tutor",
            "My Study Materials",
            "Learning Resources",
            "Adaptive Practice",
            "Chat History",
            # Planning
            "Academic Goals",
            "My Study Planner",
            "Revision Schedule",
            "Study Timer",
            # Performance
            "Take Assessment",
            "My Performance",
            "Assessment History",
            "Study Progress",
            "Personalized Recommendations",
            # Account
            "Profile Management",
            "Learning Profile",
        ]
    else:
        nav_options = ["Dashboard", "Login", "Register"]

    pending_nav = st.session_state.pop("pending_nav", None)
    if pending_nav in _PAGE_RENDERERS:
        st.session_state["active_page"] = pending_nav
        if pending_nav in nav_options:
            st.session_state["nav_radio"] = pending_nav

    current_page = st.session_state.get("active_page", "Dashboard")
    if current_page not in _PAGE_RENDERERS:
        current_page = "Dashboard"
        st.session_state["active_page"] = current_page

    if st.session_state.get("nav_radio") not in nav_options:
        st.session_state["nav_radio"] = current_page if current_page in nav_options else "Dashboard"

    with st.sidebar:
        st.markdown("### 🎓 AI Learning Companion")
        st.caption("Personalized Study & AI Mentoring")

        if authenticated:
            student = st.session_state["current_student"]
            st.success(f"Signed in as **{student.get('full_name', 'Student')}**")
            st.caption(student.get("email", ""))
        else:
            st.info("Welcome · Sign in or create an account")

        st.divider()

        def _format_nav_label(name: str) -> str:
            if not authenticated:
                return "Home" if name == "Dashboard" else name
            return _GROUP_LABELS.get(name, name)

        selected_page = st.radio(
            "Navigation",
            options=nav_options,
            key="nav_radio",
            format_func=_format_nav_label,
            label_visibility="collapsed",
        )

        prev_radio = st.session_state.get("_last_nav_radio", selected_page)
        st.session_state["_last_nav_radio"] = selected_page

        if selected_page != prev_radio or current_page in nav_options:
            render_page = selected_page
            st.session_state["active_page"] = selected_page
        else:
            render_page = current_page

        if authenticated:
            st.divider()
            if st.button("Logout", use_container_width=True, key="sidebar_logout_btn"):
                token = st.session_state.get("access_token")
                if token:
                    logout_student(token)
                clear_auth_session("You have been logged out securely.")
                navigate_to("Login")
                st.rerun()

    return render_page


def main() -> None:
    """Run the Streamlit application."""
    init_session_state()
    inject_theme_css()
    selected_page = _render_sidebar()

    mod_name, fn_name = _PAGE_RENDERERS.get(selected_page, _PAGE_RENDERERS["Dashboard"])
    getattr(importlib.import_module(mod_name), fn_name)()


if __name__ == "__main__":
    main()
