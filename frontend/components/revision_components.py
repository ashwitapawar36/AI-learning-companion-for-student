"""Reusable Streamlit components for Spaced Repetition due, overdue, and upcoming items."""

from typing import Any

import streamlit as st


def render_revision_card(sched: dict[str, Any], key_prefix: str = "rev") -> None:
    """Render concise summary details for a spaced repetition schedule card."""
    overdue_tag = (
        f"🔴 Overdue by {sched.get('days_overdue', 0)} day(s)"
        if sched.get("is_overdue")
        else f"📅 Next Review: {sched.get('next_review_date')}"
    )
    st.markdown(f"**{sched.get('topic_name', 'Topic')}** ({sched.get('subject_name', '')})")
    st.caption(
        f"{overdue_tag} | Interval: {sched.get('current_interval_days')} day(s) | "
        f"Completed: {sched.get('repetition_count', 0)} | Last rating: {sched.get('last_rating') or 'First review'}"
    )
