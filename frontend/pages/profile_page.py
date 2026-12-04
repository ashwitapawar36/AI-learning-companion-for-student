"""Protected student profile management page."""

import streamlit as st

from frontend.components.ui_helpers import (
    ACADEMIC_LEVEL_OPTIONS,
    DIFFICULTY_OPTIONS,
    LEARNING_STYLE_OPTIONS,
    clear_auth_session,
    is_authenticated,
    navigate_to,
    set_auth_session,
)
from frontend.utils.api_client import get_student_profile, update_student_profile


def render_profile_page() -> None:
    """Render profile management form for authenticated students only."""
    if not is_authenticated():
        st.title("Profile Management")
        st.warning("Authentication required: please log in to view or edit your student profile.")
        col1, col2, _ = st.columns([1, 1.2, 3.8])
        with col1:
            if st.button("Go to Login", type="primary", use_container_width=True):
                navigate_to("Login")
                st.rerun()
        with col2:
            if st.button("Register Account", use_container_width=True):
                navigate_to("Register")
                st.rerun()
        return

    token = st.session_state["access_token"]
    latest = get_student_profile(token)
    if latest["reachable"]:
        if latest["ok"]:
            set_auth_session(token, latest["data"])
        elif latest["status_code"] in (401, 403):
            clear_auth_session("Your session expired or was logged out. Please sign in again.")
            navigate_to("Login")
            st.rerun()
            return
        else:
            st.error(latest["error"] or "Could not load your latest profile.")

    student = st.session_state["current_student"]
    profile = student.get("profile") or {}
    extra_prefs = student.get("learning_preferences") or {}

    st.title("Profile Management")
    st.caption("Update your personal academic details, learning style, explanation difficulty, and study goals.")

    current_level = student.get("academic_level", ACADEMIC_LEVEL_OPTIONS[1])
    level_options = (
        ACADEMIC_LEVEL_OPTIONS
        if current_level in ACADEMIC_LEVEL_OPTIONS
        else [current_level, *ACADEMIC_LEVEL_OPTIONS]
    )

    current_style = profile.get("preferred_learning_style", LEARNING_STYLE_OPTIONS[0])
    style_idx = (
        LEARNING_STYLE_OPTIONS.index(current_style)
        if current_style in LEARNING_STYLE_OPTIONS
        else 0
    )

    current_diff = str(profile.get("preferred_explanation_difficulty", "intermediate")).lower()
    diff_idx = DIFFICULTY_OPTIONS.index(current_diff) if current_diff in DIFFICULTY_OPTIONS else 1

    with st.form("profile_update_form"):
        st.subheader("Personal & Academic Information")
        col1, col2 = st.columns(2)
        with col1:
            full_name = st.text_input("Full name", value=student.get("full_name", ""))
            academic_level = st.selectbox(
                "Academic level",
                options=level_options,
                index=level_options.index(current_level),
            )
        with col2:
            st.text_input("Email", value=student.get("email", ""), disabled=True)
            course_or_stream = st.text_input(
                "Course / stream",
                value=student.get("course_or_stream", ""),
            )

        bio = st.text_area(
            "Bio & current study focus",
            value=profile.get("bio") or "",
            placeholder="Share what courses or topics you are focusing on this semester...",
            height=90,
        )

        st.subheader("Learning Preferences & Goals")
        pref_col1, pref_col2, pref_col3 = st.columns(3)
        with pref_col1:
            preferred_learning_style = st.selectbox(
                "Preferred learning style",
                options=LEARNING_STYLE_OPTIONS,
                index=style_idx,
            )
        with pref_col2:
            preferred_explanation_difficulty = st.selectbox(
                "Preferred explanation difficulty",
                options=DIFFICULTY_OPTIONS,
                index=diff_idx,
                format_func=lambda x: x.title(),
            )
        with pref_col3:
            daily_study_goal = st.number_input(
                "Daily study goal (minutes)",
                min_value=10,
                max_value=720,
                step=10,
                value=int(profile.get("daily_study_goal", 60)),
            )

        interests_raw = st.text_input(
            "Areas of interest (comma-separated)",
            value=", ".join(profile.get("areas_of_interest") or []),
            placeholder="e.g., Data Structures, Machine Learning, Linear Algebra",
        )

        toggle_col1, toggle_col2 = st.columns(2)
        with toggle_col1:
            needs_worked_examples = st.checkbox(
                "Include worked examples in explanations",
                value=bool(extra_prefs.get("needs_worked_examples", True)),
            )
        with toggle_col2:
            prefer_short_summaries = st.checkbox(
                "Prefer concise summaries before deep dives",
                value=bool(extra_prefs.get("prefer_short_summaries", False)),
            )

        saved = st.form_submit_button("Save Profile Changes", type="primary", use_container_width=True)

    if saved:
        if len(full_name.strip()) < 2:
            st.error("Full name must be at least 2 characters.")
            return

        areas_of_interest = [part.strip() for part in interests_raw.split(",") if part.strip()]
        payload = {
            "full_name": full_name.strip(),
            "academic_level": academic_level,
            "course_or_stream": course_or_stream.strip(),
            "bio": bio.strip() or None,
            "preferred_learning_style": preferred_learning_style,
            "preferred_explanation_difficulty": preferred_explanation_difficulty,
            "daily_study_goal": int(daily_study_goal),
            "areas_of_interest": areas_of_interest,
            "learning_preferences": {
                "needs_worked_examples": needs_worked_examples,
                "prefer_short_summaries": prefer_short_summaries,
            },
        }
        update_resp = update_student_profile(token, payload)
        if update_resp["ok"]:
            set_auth_session(token, update_resp["data"])
            st.success("Profile changes saved to your student account.")
        elif update_resp["status_code"] in (401, 403):
            clear_auth_session("Your session expired or was logged out. Please sign in again.")
            navigate_to("Login")
            st.rerun()
        else:
            st.error(update_resp["error"] or "Failed to update profile.")
