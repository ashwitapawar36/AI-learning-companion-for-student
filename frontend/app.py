"""Streamlit frontend entry point for the AI Learning Companion."""

import importlib
import streamlit as st

from frontend.components.ui_helpers import (
    PLANNED_FEATURES,
    clear_auth_session,
    init_session_state,
    inject_theme_css,
    is_authenticated,
    navigate_to,
)
from frontend.utils.api_client import DEFAULT_BACKEND_URL, logout_student

_PAGE_RENDERERS: dict[str, tuple[str, str]] = {
    "Dashboard": ("frontend.pages.dashboard_page", "render_dashboard_page"),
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

PLANNED_PAGE_NAMES = [item[0] for item in PLANNED_FEATURES]
PROTECTED_PAGE_NAMES = {
    "Profile Management",
    "Learning Profile",
    "Take Assessment",
    "Assessment Results",
    "Assessment History",
    "My Performance",
    "Personalized Recommendations",
    "My Study Materials",
    "AI Tutor",
    "Chat History",
    "Learning Resources",
    "Adaptive Practice",
    "Academic Goals",
    "My Study Planner",
    "Revision Schedule",
    "Study Timer",
    "Study Progress",
}

_GROUP_LABELS = {
    "AI Tutor": "Learning · AI Tutor",
    "Chat History": "Learning · Chat History",
    "My Study Materials": "Learning · My Study Materials",
    "Learning Resources": "Learning · Learning Resources",
    "Adaptive Practice": "Learning · Adaptive Practice",
    "Academic Goals": "Planning · Academic Goals",
    "My Study Planner": "Planning · My Study Planner",
    "Revision Schedule": "Planning · Revision Schedule",
    "Study Timer": "Planning · Study Timer",
    "Take Assessment": "Performance · Take Assessment",
    "Assessment Results": "Performance · Assessment Results",
    "Assessment History": "Performance · Assessment History",
    "My Performance": "Performance · My Performance",
    "Study Progress": "Performance · Study Progress",
    "Personalized Recommendations": "Performance · Recommendations",
    "Learning Profile": "Account · Learning Profile",
}


def _render_planned_page(page_name: str) -> None:
    """Display an auth-aware placeholder for Phase 5 pages."""
    if not is_authenticated():
        st.title(page_name)
        st.warning("Please log in or register to access protected study modules once available.")
        return

    matched = next((item for item in PLANNED_FEATURES if item[0] == page_name), None)
    phase_label = matched[1] if matched else "Future Phase"
    description = matched[2] if matched else "This feature is scheduled for a future phase."
    st.title(page_name)
    st.info(f"**Planned Feature ({phase_label}):** This module is scheduled for a future phase.")
    st.write(description)


def _render_sidebar() -> str:
    """Render authentication-aware grouped sidebar navigation and logout control."""
    authenticated = is_authenticated()
    if authenticated:
        active_pages = [
            "Dashboard",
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
            "My Performance",
            "Take Assessment",
            "Assessment Results",
            "Assessment History",
            "Study Progress",
            "Personalized Recommendations",
            # Account
            "Profile Management",
            "Learning Profile",
        ]
    else:
        active_pages = [
            "Dashboard",
            "Login",
            "Register",
            "AI Tutor",
            "My Study Materials",
            "Learning Resources",
            "Adaptive Practice",
            "Chat History",
            "Academic Goals",
            "My Study Planner",
            "Revision Schedule",
            "Study Timer",
            "My Performance",
            "Take Assessment",
            "Assessment History",
            "Study Progress",
            "Personalized Recommendations",
            "Profile Management",
            "Learning Profile",
        ]

    all_options = active_pages + PLANNED_PAGE_NAMES

    pending_nav = st.session_state.pop("pending_nav", None)
    if pending_nav in all_options:
        st.session_state["active_page"] = pending_nav
        st.session_state["nav_radio"] = pending_nav

    current_page = st.session_state.get("active_page", "Dashboard")
    if current_page not in all_options:
        current_page = "Dashboard"
        st.session_state["active_page"] = current_page

    if st.session_state.get("nav_radio") not in all_options:
        st.session_state["nav_radio"] = current_page

    with st.sidebar:
        st.title("🎓 Learning Companion")
        st.caption("Phase 4: Intelligent Study Planner & Adaptive Practice")

        if authenticated:
            student = st.session_state["current_student"]
            st.success(f"Signed in as **{student.get('full_name', 'Student')}**")
            st.caption(student.get("email", ""))
        else:
            st.info("Not signed in")

        st.divider()

        def _format_nav_label(name: str) -> str:
            if name in PLANNED_PAGE_NAMES:
                return f"{name} (Planned)"
            if name == "Profile Management":
                return "Account · My Profile" if authenticated else "My Profile (Login Required)"
            display = _GROUP_LABELS.get(name, name)
            if name in PROTECTED_PAGE_NAMES and not authenticated:
                return f"{display} (Login Required)"
            return display

        selected_page = st.radio(
            "Navigation",
            options=all_options,
            key="nav_radio",
            format_func=_format_nav_label,
        )
        st.session_state["active_page"] = selected_page

        if authenticated:
            st.divider()
            if st.button("Logout", use_container_width=True, key="sidebar_logout_btn"):
                token = st.session_state.get("access_token")
                if token:
                    logout_student(token)
                clear_auth_session("You have been logged out securely.")
                navigate_to("Login")
                st.rerun()

        st.divider()
        st.caption(f"Backend URL: `{DEFAULT_BACKEND_URL}`")

    return selected_page


def main() -> None:
    """Run the Streamlit application."""
    init_session_state()
    inject_theme_css()
    selected_page = _render_sidebar()

    target = _PAGE_RENDERERS.get(selected_page)
    if target is not None:
        mod_name, fn_name = target
        getattr(importlib.import_module(mod_name), fn_name)()
    else:
        _render_planned_page(selected_page)


if __name__ == "__main__":
    main()
