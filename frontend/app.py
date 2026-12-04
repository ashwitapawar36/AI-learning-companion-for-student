"""Streamlit frontend entry point for the AI Learning Companion."""

import streamlit as st

from frontend.components.ui_helpers import (
    PLANNED_FEATURES,
    clear_auth_session,
    init_session_state,
    inject_theme_css,
    is_authenticated,
    navigate_to,
)
from frontend.pages.assessment_history_page import render_assessment_history_page
from frontend.pages.assessment_page import render_assessment_page
from frontend.pages.assessment_results_page import render_assessment_results_page
from frontend.pages.ai_tutor_page import render_ai_tutor_page
from frontend.pages.chat_history_page import render_chat_history_page
from frontend.pages.dashboard_page import render_dashboard_page
from frontend.pages.learning_profile_page import render_learning_profile_page
from frontend.pages.login_page import render_login_page
from frontend.pages.performance_page import render_performance_page
from frontend.pages.profile_page import render_profile_page
from frontend.pages.recommendations_page import render_recommendations_page
from frontend.pages.register_page import render_register_page
from frontend.pages.study_materials_page import render_study_materials_page
from frontend.utils.api_client import DEFAULT_BACKEND_URL, logout_student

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
}


def _render_planned_page(page_name: str) -> None:
    """Display an auth-aware placeholder for Phase 3-5 pages."""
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
    """Render authentication-aware sidebar navigation and logout control."""
    authenticated = is_authenticated()
    if authenticated:
        active_pages = [
            "Dashboard",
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
        ]
    else:
        active_pages = [
            "Dashboard",
            "Login",
            "Register",
            "Profile Management",
            "Learning Profile",
            "Take Assessment",
            "Assessment History",
            "My Performance",
            "Personalized Recommendations",
            "My Study Materials",
            "AI Tutor",
            "Chat History",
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
        st.caption("Phase 3: RAG & Personalized AI Tutor")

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
                return "My Profile" if authenticated else "My Profile (Login Required)"
            if name in PROTECTED_PAGE_NAMES and not authenticated:
                return f"{name} (Login Required)"
            return name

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

    if selected_page == "Dashboard":
        render_dashboard_page()
    elif selected_page == "Login":
        render_login_page()
    elif selected_page == "Register":
        render_register_page()
    elif selected_page == "Profile Management":
        render_profile_page()
    elif selected_page == "Learning Profile":
        render_learning_profile_page()
    elif selected_page == "Take Assessment":
        render_assessment_page()
    elif selected_page == "Assessment Results":
        render_assessment_results_page()
    elif selected_page == "Assessment History":
        render_assessment_history_page()
    elif selected_page == "My Performance":
        render_performance_page()
    elif selected_page == "Personalized Recommendations":
        render_recommendations_page()
    elif selected_page == "My Study Materials":
        render_study_materials_page()
    elif selected_page == "AI Tutor":
        render_ai_tutor_page()
    elif selected_page == "Chat History":
        render_chat_history_page()
    else:
        _render_planned_page(selected_page)


if __name__ == "__main__":
    main()
