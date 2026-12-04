"""Personalized learning recommendations page (Modules 2.6 & 2.7)."""

import streamlit as st

from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    require_auth_guard,
)
from frontend.utils.api_client import get_recommendations

PRIORITY_COLORS = {
    "high": "🔴 High Priority",
    "medium": "🟡 Medium Priority",
    "low": "🔵 Low Priority",
}


def render_recommendations_page() -> None:
    """Display adaptive summary and personalized study recommendations."""
    if not require_auth_guard("Personalized Recommendations"):
        return

    token = st.session_state["access_token"]
    st.title("Personalized Recommendations")
    st.caption(
        "Generated from your actual learning profile, daily study goal, and assessment performance."
    )

    with st.spinner("Generating adaptive recommendations..."):
        resp = get_recommendations(token)
    if handle_api_auth_error(resp):
        return
    if not resp["ok"]:
        st.error(resp["error"] or "Could not load personalized recommendations.")
        return

    data = resp["data"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Self-Assessed Level", data.get("self_assessed_knowledge_level", "Beginner"))
    m2.metric(
        "Assessment-Derived Level",
        data.get("assessment_derived_knowledge_level") or "Not yet assessed",
    )
    m3.metric("Recommended Difficulty", data.get("recommended_difficulty", "Beginner"))
    m4.metric(
        "Suggested Study Block",
        f"{data.get('recommended_daily_study_minutes', 60)} min/day",
    )

    st.info(f"**Adaptive Summary ({data.get('evidence_status', 'Insufficient')} evidence):** {data.get('adaptive_summary', '')}")
    st.success(f"**Next Suggested Activity:** {data.get('next_suggested_activity', '')}")

    col_cta1, col_cta2, _ = st.columns([1.4, 1.4, 3.2])
    with col_cta1:
        if st.button("Take Recommended Assessment", type="primary", use_container_width=True):
            navigate_to("Take Assessment")
            st.rerun()
    with col_cta2:
        if st.button("Update Learning Profile", use_container_width=True):
            navigate_to("Learning Profile")
            st.rerun()

    st.divider()
    st.subheader("Actionable Study Recommendations")
    recs = data.get("recommendations") or []
    if not recs:
        st.info("No recommendations available yet.")
        return

    for rec in recs:
        priority = rec.get("priority_level", "medium")
        priority_badge = PRIORITY_COLORS.get(priority, priority.title())
        category_label = str(rec.get("category", "general")).replace("_", " ").title()
        with st.container(border=True):
            top_l, top_r = st.columns([4, 1])
            with top_l:
                st.markdown(f"#### {rec.get('title', 'Recommendation')}")
            with top_r:
                st.write(priority_badge)

            st.write(rec.get("description", ""))
            meta_parts = [f"Category: `{category_label}`", f"Suggested Difficulty: `{rec.get('suggested_difficulty', 'Beginner')}`"]
            if rec.get("subject_name"):
                meta_parts.append(f"Subject: **{rec['subject_name']}**")
            if rec.get("topic_name"):
                meta_parts.append(f"Topic: **{rec['topic_name']}**")
            st.caption(" · ".join(meta_parts))
            st.caption(f"**Why:** {rec.get('reason', '')}")
