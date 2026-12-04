"""Evaluated assessment results and question-by-question explanation review page."""

import streamlit as st

from frontend.components.assessment_components import render_question_review_card
from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    require_auth_guard,
)
from frontend.utils.api_client import get_assessment_results


def render_assessment_results_page() -> None:
    """Display evaluated assessment scores, feedback, and answer explanations."""
    if not require_auth_guard("Assessment Results"):
        return

    token = st.session_state["access_token"]
    result = st.session_state.get("last_assessment_result")
    selected_id = st.session_state.get("selected_result_id")

    if selected_id and (not result or result.get("assessment_id") != selected_id):
        with st.spinner("Loading assessment results..."):
            resp = get_assessment_results(token, int(selected_id))
        if handle_api_auth_error(resp):
            return
        if resp["ok"]:
            result = resp["data"]
            st.session_state["last_assessment_result"] = result
        else:
            st.error(resp["error"] or "Unable to load assessment results.")
            return

    if not result:
        st.title("Assessment Results")
        st.info("No assessment result is currently selected. Complete a diagnostic assessment or pick one from Assessment History.")
        col1, col2, _ = st.columns([1.3, 1.3, 3.4])
        with col1:
            if st.button("Take Assessment", type="primary", use_container_width=True):
                navigate_to("Take Assessment")
                st.rerun()
        with col2:
            if st.button("Assessment History", use_container_width=True):
                navigate_to("Assessment History")
                st.rerun()
        return

    st.title("Assessment Results")
    st.caption(
        f"Assessment #{result.get('assessment_id')} · "
        f"**{result.get('subject_name')}** · "
        f"**{result.get('topic_name') or 'All Topics'}** · "
        f"Difficulty: **{result.get('difficulty_level')}**"
    )

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Score", f"{result.get('percentage', 0.0):.1f}%")
    m2.metric("Derived Knowledge Level", result.get("derived_knowledge_level", "-"))
    m3.metric(
        "Correct Answers",
        f"{result.get('correct_count', 0)} / {result.get('total_questions', 0)}",
    )
    m4.metric(
        "Marks Earned",
        f"{result.get('earned_marks', 0)} / {result.get('total_marks', 0)}",
    )

    evidence = result.get("evidence_strength", "Provisional")
    unanswered = result.get("unanswered_questions", 0)
    st.info(
        f"**Personalized Feedback ({evidence} evidence):** {result.get('feedback_summary', '')}"
    )
    if unanswered > 0:
        st.warning(f"{unanswered} question(s) were left unanswered and scored 0 marks.")

    nav1, nav2, nav3 = st.columns(3)
    with nav1:
        if st.button("View Recommendations", type="primary", use_container_width=True):
            navigate_to("Personalized Recommendations")
            st.rerun()
    with nav2:
        if st.button("View My Performance", use_container_width=True):
            navigate_to("My Performance")
            st.rerun()
    with nav3:
        if st.button("Take Another Assessment", use_container_width=True):
            navigate_to("Take Assessment")
            st.rerun()

    st.divider()
    st.subheader("Question-by-Question Review")
    reviews = result.get("question_reviews") or []
    for idx, rev in enumerate(reviews, start=1):
        render_question_review_card(idx, rev)
