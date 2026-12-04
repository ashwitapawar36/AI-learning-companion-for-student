"""Reusable Streamlit components for rendering adaptive practice results and validation labels."""

from typing import Any

import streamlit as st

VALIDATION_LABELS = {
    "validated_bank": "Validated Question Bank",
    "source_supported": "AI-Generated (Source-Supported, Unreviewed)",
    "schema_validated": "AI-Generated (Schema-Validated, Unreviewed)",
    "human_reviewed": "Human Reviewed",
}


def render_validation_badge(validation_status: str) -> str:
    return VALIDATION_LABELS.get(validation_status, validation_status)


def render_practice_reviews(reviews: list[dict[str, Any]]) -> None:
    """Display post-submission practice answers, explanations, and source provenance."""
    for rev in reviews:
        icon = "✅" if rev.get("is_correct") else ("❌" if rev.get("is_correct") is False else "📝")
        with st.container(border=True):
            st.markdown(
                f"**{icon} Q{rev['slot_index'] + 1} ({rev['difficulty_level']})** — {rev['question_text']}"
            )
            st.caption(
                f"Source: {render_validation_badge(rev.get('validation_status', ''))} | "
                f"Grading: {rev.get('grading_mode', 'deterministic')}"
            )
            if rev.get("source_citation"):
                st.caption(f"Provenance: {rev['source_citation']}")
            st.write(f"**Your Answer:** {rev.get('student_answer') or '(Unanswered)'}")
            st.write(f"**Correct Answer:** {rev.get('correct_answer')}")
            st.info(rev.get("explanation", ""))
