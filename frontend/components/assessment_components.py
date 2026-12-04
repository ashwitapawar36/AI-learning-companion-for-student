"""Reusable Streamlit UI components for assessments and question reviews."""

from typing import Any

import streamlit as st

UNANSWERED_LABEL = "Leave unanswered / skip"


def render_question_card(
    index: int,
    total: int,
    question: dict[str, Any],
    session_id: int,
    saved_answers: dict[int, str | None],
) -> str | None:
    """Render a multiple-choice question card and return the selected option ('A'-'D' or None)."""
    qid = int(question["id"])
    options_map: dict[str, str] = question["options"]
    choices = [UNANSWERED_LABEL, "A", "B", "C", "D"]
    current_val = saved_answers.get(qid)
    default_idx = choices.index(current_val) if current_val in {"A", "B", "C", "D"} else 0

    with st.container(border=True):
        st.markdown(
            f"**Question {index} of {total}** · "
            f"`{question.get('topic_name', 'Topic')}` · "
            f"`{question.get('difficulty_level', '')}` · "
            f"`{question.get('marks', 1)} mark(s)`"
        )
        st.write(question["question_text"])

        def _format_option(opt: str) -> str:
            if opt == UNANSWERED_LABEL:
                return UNANSWERED_LABEL
            return f"{opt}. {options_map.get(opt, '')}"

        selected = st.radio(
            label=f"Select answer for question {index}",
            options=choices,
            index=default_idx,
            format_func=_format_option,
            key=f"assess_{session_id}_q_{qid}",
            label_visibility="collapsed",
        )
    return None if selected == UNANSWERED_LABEL else selected


def render_question_review_card(index: int, review: dict[str, Any]) -> None:
    """Render a post-submission question review card with explanation."""
    is_correct = bool(review.get("is_correct"))
    selected = review.get("selected_option")
    correct = review.get("correct_option")
    options = review.get("options") or {}

    status_badge = "✅ Correct" if is_correct else ("⚪ Unanswered" if selected is None else "❌ Incorrect")

    with st.expander(
        f"Q{index}: {status_badge} — {review.get('topic_name', '')} "
        f"({review.get('marks_awarded', 0)}/{review.get('marks_possible', 1)} marks)",
        expanded=not is_correct,
    ):
        st.write(review.get("question_text", ""))
        for opt_key in ("A", "B", "C", "D"):
            opt_text = options.get(opt_key, "")
            marker = ""
            if opt_key == correct:
                marker = " **(Correct Answer)**"
            elif opt_key == selected and not is_correct:
                marker = " **(Your Selection)**"
            st.write(f"- **{opt_key}.** {opt_text}{marker}")

        st.info(f"**Explanation:** {review.get('explanation', 'No explanation available.')}")
