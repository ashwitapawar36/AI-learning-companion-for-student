"""Reusable Streamlit components for displaying ordered study plan slots and priority breakdowns."""

from typing import Any

import streamlit as st

STATUS_ICON_MAP = {
    "completed": "✅ Completed",
    "in_progress": "🟡 In Progress",
    "pending": "⏳ Pending",
    "missed": "🔴 Missed",
    "skipped": "⏭️ Skipped",
}

PRIORITY_ICON_MAP = {
    "high": "🔥 High",
    "medium": "⚖️ Medium",
    "low": "🌱 Low",
}


def render_priority_badge(label: str) -> str:
    return PRIORITY_ICON_MAP.get(label, label.title())


def render_activity_status_badge(status_val: str) -> str:
    return STATUS_ICON_MAP.get(status_val, status_val.title())


def render_topic_priorities_panel(priorities: list[dict[str, Any]]) -> None:
    """Display explainable weighted topic priorities without conflating unassessed topics with weak."""
    if not priorities:
        st.info("No topic priorities computed yet.")
        return
    st.caption(
        "Topic priority weights are initial configurable engineering assumptions "
        "(35% knowledge gap, 25% exam urgency, 15% goal relevance, 15% revision urgency, 10% self-reported difficulty)."
    )
    for item in priorities[:8]:
        with st.container(border=True):
            c1, c2, c3 = st.columns([3.5, 1.5, 1.5])
            with c1:
                st.markdown(f"**{item['topic_name']}** ({item['subject_name']})")
                st.caption(item.get("reason", ""))
            with c2:
                st.metric("Priority Score", f"{item['priority_score']:.2f}")
            with c3:
                st.markdown(f"**{render_priority_badge(item['priority_label'])}**")
                st.caption(f"Evidence: {item.get('evidence_status', 'Unassessed')}")
