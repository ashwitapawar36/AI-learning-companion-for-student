"""Student dashboard page combining Phase 0 connectivity and Phase 1 student overview."""

import streamlit as st

from frontend.components.ui_helpers import (
    PLANNED_FEATURES,
    clear_auth_session,
    is_authenticated,
    navigate_to,
    render_connectivity_panel,
    set_auth_session,
)
from frontend.utils.api_client import get_current_student, logout_student


def _handle_logout() -> None:
    token = st.session_state.get("access_token")
    if token:
        logout_student(token)
    clear_auth_session("You have been logged out securely.")
    navigate_to("Login")
    st.rerun()


def render_dashboard_page() -> None:
    """Render the landing dashboard for unauthenticated users or personalized student dashboard."""
    if is_authenticated():
        token = st.session_state["access_token"]
        me_resp = get_current_student(token)
        if me_resp["reachable"]:
            if me_resp["ok"]:
                set_auth_session(token, me_resp["data"])
            elif me_resp["status_code"] in (401, 403):
                clear_auth_session("Your session expired or was logged out. Please sign in again.")
                navigate_to("Login")
                st.rerun()
                return

        student = st.session_state["current_student"]
        profile = student.get("profile") or {}
        full_name = student.get("full_name", "Student")

        st.markdown(
            f"""
            <div class="hero-card">
                <div class="hero-title">Welcome back, {full_name}!</div>
                <p class="hero-subtitle">
                    Your AI Learning Companion workspace is active. Review your academic details and learning preferences below,
                    or customize your study profile before exploring upcoming AI modules.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        action_col1, action_col2, _ = st.columns([1.4, 1.1, 3.5])
        with action_col1:
            if st.button("Manage Profile", type="primary", use_container_width=True):
                navigate_to("Profile Management")
                st.rerun()
        with action_col2:
            if st.button("Logout", use_container_width=True):
                _handle_logout()

        col_summary, col_acad, col_prefs = st.columns(3)

        with col_summary:
            st.markdown("#### Profile Summary")
            st.metric("Daily Study Goal", f"{profile.get('daily_study_goal', 60)} min/day")
            st.write("**Bio:**", profile.get("bio") or "No bio added yet.")
            interests = profile.get("areas_of_interest") or []
            st.write("**Interests:**", ", ".join(interests) if interests else "Not set yet")

        with col_acad:
            st.markdown("#### Academic Information")
            st.write("**Email:**", student.get("email", "-"))
            st.write("**Academic Level:**", student.get("academic_level", "-"))
            st.write("**Course / Stream:**", student.get("course_or_stream") or "Not specified")
            st.write("**Account Status:**", str(student.get("account_status", "active")).title())

        with col_prefs:
            st.markdown("#### Learning Preferences")
            st.write("**Learning Style:**", profile.get("preferred_learning_style", "Step-by-Step"))
            st.write(
                "**Explanation Difficulty:**",
                str(profile.get("preferred_explanation_difficulty", "intermediate")).title(),
            )
            extra_prefs = student.get("learning_preferences") or {}
            if extra_prefs:
                for key, val in extra_prefs.items():
                    label = key.replace("_", " ").title()
                    st.write(f"**{label}:**", val)
            else:
                st.caption("No extra learning preference flags saved yet.")

    else:
        st.markdown(
            """
            <div class="hero-card">
                <div class="hero-title">AI Learning Companion for Students</div>
                <p class="hero-subtitle">
                    Welcome! Sign in or create a student account to personalize your learning style, academic stream,
                    and daily study goals. Personalized dashboard features and profile management require authentication.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        cta_col1, cta_col2, _ = st.columns([1.1, 1.2, 3.7])
        with cta_col1:
            if st.button("Login", type="primary", use_container_width=True):
                navigate_to("Login")
                st.rerun()
        with cta_col2:
            if st.button("Register", use_container_width=True):
                navigate_to("Register")
                st.rerun()

    st.divider()
    render_connectivity_panel()

    st.divider()
    st.subheader("Planned Features Roadmap")
    st.caption("Phase 1 enables Registration, Login, Dashboard, and Profile Management. Upcoming modules are listed below.")

    left_col, right_col = st.columns(2)
    for idx, (title, phase_label, description) in enumerate(PLANNED_FEATURES):
        target_col = left_col if idx % 2 == 0 else right_col
        with target_col:
            st.markdown(
                f"""
                <div class="feature-card">
                    <div class="feature-title">{title} <span class="badge-planned">{phase_label} · Coming Soon</span></div>
                    <p class="feature-desc">{description}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
