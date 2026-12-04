"""Student knowledge analysis and advanced performance visualization page."""

import streamlit as st

from frontend.components.performance_components import (
    render_difficulty_accuracy_chart,
    render_score_trend_chart,
    render_strengths_weaknesses_summary,
    render_subject_performance_chart,
    render_topic_mastery_chart,
)
from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    render_page_header,
    require_auth_guard,
)
from frontend.utils.api_client import get_mentor_overview, get_performance_overview


def render_performance_page() -> None:
    """Display comprehensive assessment performance, filters, and mentor difficulty indicators."""
    if not require_auth_guard("My Performance"):
        return

    token = st.session_state["access_token"]
    render_page_header(
        "📊 My Performance & Knowledge Analysis",
        "Measured accuracy across completed assessments — separate from adaptive practice and study time.",
    )

    with st.spinner("Analyzing your assessment performance..."):
        resp = get_performance_overview(token)
    if handle_api_auth_error(resp):
        return
    if not resp["ok"]:
        st.error(resp["error"] or "Unable to load performance analytics.")
        return

    perf = resp["data"]
    self_level = perf.get("self_assessed_knowledge_level", "Beginner")
    derived_level = perf.get("assessment_derived_knowledge_level")
    evidence = perf.get("evidence_status", "Insufficient")

    if not perf.get("has_assessments"):
        c1, c2, c3 = st.columns(3)
        c1.metric("Completed Assessments", 0)
        c2.metric("Self-Assessed Level", self_level)
        c3.metric("Assessment-Derived Level", "Not yet assessed")

        st.info(
            "You have not completed any diagnostic assessments yet. "
            "No topics are classified as weaknesses until you are assessed."
        )
        if st.button("Start Diagnostic Assessment", type="primary"):
            navigate_to("Take Assessment")
            st.rerun()
        return

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Assessments Completed", perf.get("total_assessments_completed", 0))
    m2.metric("Average Score", f"{perf.get('overall_average_score', 0.0):.1f}%")
    m3.metric("Latest Score", f"{perf.get('latest_assessment_score', 0.0):.1f}%")
    m4.metric("Self-Assessed Level", self_level)
    m5.metric("Derived Level", f"{derived_level} ({evidence})")

    st.caption(
        f"Correct Answers: {perf.get('correct_answer_percentage', 0.0):.1f}% | "
        f"Incorrect / Unanswered: {perf.get('incorrect_answer_percentage', 0.0):.1f}% | "
        f"Questions Evaluated: {perf.get('total_questions_answered', 0)}"
    )

    topic_perf = perf.get("topic_performance") or []
    subject_names = sorted({tp.get("subject_name", "") for tp in topic_perf if tp.get("subject_name")})
    if subject_names:
        sel_subj = st.selectbox("Filter Topic Chart by Subject", options=["All Subjects"] + subject_names, key="perf_subj_filter")
        filtered_topics = topic_perf if sel_subj == "All Subjects" else [tp for tp in topic_perf if tp.get("subject_name") == sel_subj]
    else:
        filtered_topics = topic_perf

    st.divider()
    col_ch1, col_ch2 = st.columns(2)
    with col_ch1:
        render_score_trend_chart(perf.get("score_trend") or [])
    with col_ch2:
        render_subject_performance_chart(perf.get("subject_performance") or [])

    col_ch3, col_ch4 = st.columns(2)
    with col_ch3:
        render_topic_mastery_chart(filtered_topics)
    with col_ch4:
        render_difficulty_accuracy_chart(perf.get("difficulty_performance") or [])

    st.divider()
    st.subheader("Strengths, Revision Areas & Weaknesses")
    render_strengths_weaknesses_summary(perf)

    mentor_resp = get_mentor_overview(token)
    if mentor_resp.get("ok") and isinstance(mentor_resp.get("data"), dict):
        attn = mentor_resp["data"].get("topics_needing_attention") or []
        if attn:
            st.divider()
            st.subheader("AI Mentor Early Difficulty Flags")
            for item in attn[:4]:
                st.write(f"- **{item['topic_name']}** ({item['indicator_level']}): {item['reasons'][0] if item.get('reasons') else ''}")
