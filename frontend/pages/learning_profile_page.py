"""Extended student learning profile management page (Module 2.1)."""

import streamlit as st

from frontend.components.ui_helpers import (
    DIFFICULTY_OPTIONS,
    LEARNING_PACE_OPTIONS,
    LEARNING_STYLE_OPTIONS,
    PREFERRED_LANGUAGE_OPTIONS,
    SELF_KNOWLEDGE_OPTIONS,
    handle_api_auth_error,
    require_auth_guard,
    set_auth_session,
)
from frontend.utils.api_client import (
    get_learning_profile,
    get_student_profile,
    update_learning_profile,
)


def _split_csv(raw: str) -> list[str]:
    return [part.strip() for part in raw.split(",") if part.strip()]


def render_learning_profile_page() -> None:
    """Render the extended learning profile form with completion tracking."""
    if not require_auth_guard("Learning Profile"):
        return

    token = st.session_state["access_token"]
    with st.spinner("Loading your learning profile..."):
        resp = get_learning_profile(token)

    if handle_api_auth_error(resp):
        return
    if not resp["ok"]:
        st.error(resp["error"] or "Could not load your learning profile.")
        return

    lp = resp["data"]
    completion = int(lp.get("profile_completion_percentage", 0))
    missing_fields = lp.get("missing_profile_fields") or []

    st.title("Learning Profile & Personalization")
    st.caption(
        "Tell your companion what you are studying, where you feel challenged, and how you prefer to learn. "
        "Your learning style is treated as a flexible preference—not a fixed limit."
    )

    prog_col, info_col = st.columns([2, 3])
    with prog_col:
        st.metric("Profile Completion", f"{completion}%")
        st.progress(min(max(completion, 0), 100) / 100.0)
    with info_col:
        if missing_fields:
            st.info(f"Add these details to reach 100%: {', '.join(missing_fields)}")
        else:
            st.success("Your learning profile is 100% complete!")

    current_lang = lp.get("preferred_learning_language", "English")
    lang_options = (
        PREFERRED_LANGUAGE_OPTIONS
        if current_lang in PREFERRED_LANGUAGE_OPTIONS
        else [current_lang, *PREFERRED_LANGUAGE_OPTIONS]
    )
    current_self_level = lp.get("self_assessed_knowledge_level", "Beginner")
    self_idx = (
        SELF_KNOWLEDGE_OPTIONS.index(current_self_level)
        if current_self_level in SELF_KNOWLEDGE_OPTIONS
        else 0
    )
    current_pace = lp.get("preferred_learning_pace", "moderate")
    pace_idx = (
        LEARNING_PACE_OPTIONS.index(current_pace)
        if current_pace in LEARNING_PACE_OPTIONS
        else 1
    )
    current_style = lp.get("preferred_learning_style", "Step-by-Step")
    style_idx = (
        LEARNING_STYLE_OPTIONS.index(current_style)
        if current_style in LEARNING_STYLE_OPTIONS
        else 0
    )
    current_diff = str(lp.get("preferred_explanation_difficulty", "intermediate")).lower()
    diff_idx = DIFFICULTY_OPTIONS.index(current_diff) if current_diff in DIFFICULTY_OPTIONS else 1

    with st.form("learning_profile_form"):
        st.subheader("Academic Scope & Challenges")
        subjects_studied_raw = st.text_input(
            "Subjects studied (comma-separated)",
            value=", ".join(lp.get("subjects_studied") or []),
            placeholder="e.g., Python Programming, Database Management Systems, Mathematics",
        )
        col_ch1, col_ch2 = st.columns(2)
        with col_ch1:
            difficult_subjects_raw = st.text_input(
                "Difficult subjects (comma-separated)",
                value=", ".join(lp.get("difficult_subjects") or []),
                placeholder="e.g., Mathematics, Computer Networks",
            )
        with col_ch2:
            difficult_topics_raw = st.text_input(
                "Difficult topics (comma-separated)",
                value=", ".join(lp.get("difficult_topics") or []),
                placeholder="e.g., Normalization, Eigenvalues, Recursion",
            )

        st.subheader("Self-Assessed Background & Goals")
        col_g1, col_g2, col_g3 = st.columns(3)
        with col_g1:
            self_assessed_knowledge_level = st.selectbox(
                "Self-assessed knowledge level",
                options=SELF_KNOWLEDGE_OPTIONS,
                index=self_idx,
            )
        with col_g2:
            preferred_learning_pace = st.selectbox(
                "Preferred learning pace",
                options=LEARNING_PACE_OPTIONS,
                index=pace_idx,
                format_func=lambda x: x.title(),
            )
        with col_g3:
            preferred_learning_language = st.selectbox(
                "Preferred learning language",
                options=lang_options,
                index=lang_options.index(current_lang),
            )

        learning_objectives = st.text_area(
            "Learning objectives",
            value=lp.get("learning_objectives") or "",
            placeholder="What concrete skills or concepts do you want to master this term?",
            height=80,
        )
        academic_goals = st.text_area(
            "Academic goals",
            value=lp.get("academic_goals") or "",
            placeholder="e.g., Score 85%+ in DBMS midterm and build strong Python fundamentals.",
            height=80,
        )

        st.subheader("Explanation & Study Preferences")
        col_p1, col_p2, col_p3 = st.columns(3)
        with col_p1:
            preferred_learning_style = st.selectbox(
                "Preferred learning style",
                options=LEARNING_STYLE_OPTIONS,
                index=style_idx,
            )
        with col_p2:
            preferred_explanation_difficulty = st.selectbox(
                "Preferred explanation difficulty",
                options=DIFFICULTY_OPTIONS,
                index=diff_idx,
                format_func=lambda x: x.title(),
            )
        with col_p3:
            daily_study_goal = st.number_input(
                "Daily study goal (minutes)",
                min_value=10,
                max_value=720,
                step=10,
                value=int(lp.get("daily_study_goal", 60)),
            )

        submitted = st.form_submit_button(
            "Save Learning Profile",
            type="primary",
            use_container_width=True,
        )

    if submitted:
        payload = {
            "subjects_studied": _split_csv(subjects_studied_raw),
            "difficult_subjects": _split_csv(difficult_subjects_raw),
            "difficult_topics": _split_csv(difficult_topics_raw),
            "self_assessed_knowledge_level": self_assessed_knowledge_level,
            "preferred_learning_pace": preferred_learning_pace,
            "preferred_learning_language": preferred_learning_language,
            "learning_objectives": learning_objectives.strip() or None,
            "academic_goals": academic_goals.strip() or None,
            "preferred_learning_style": preferred_learning_style,
            "preferred_explanation_difficulty": preferred_explanation_difficulty,
            "daily_study_goal": int(daily_study_goal),
        }
        with st.spinner("Saving learning profile and updating recommendations..."):
            upd = update_learning_profile(token, payload)
        if handle_api_auth_error(upd):
            return
        if upd["ok"]:
            refreshed_student = get_student_profile(token)
            if refreshed_student["ok"]:
                set_auth_session(token, refreshed_student["data"])
            new_pct = upd["data"].get("profile_completion_percentage", completion)
            st.success(f"Learning profile saved! Completion is now {new_pct}%.")
            st.rerun()
        else:
            st.error(upd["error"] or "Failed to update learning profile.")
