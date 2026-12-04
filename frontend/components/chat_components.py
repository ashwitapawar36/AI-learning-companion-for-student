"""Reusable Streamlit chat message and feedback UI components for the AI Tutor."""

from typing import Any

import streamlit as st

from frontend.components.citation_components import render_citations_list
from frontend.components.ui_helpers import handle_api_auth_error
from frontend.utils.api_client import submit_tutor_feedback

FEEDBACK_BUTTONS = [
    ("helpful", "👍 Helpful"),
    ("not_helpful", "👎 Needs Work"),
    ("too_difficult", "🤯 Too Hard"),
    ("too_simple", "🪶 Too Simple"),
    ("still_confused", "❓ Clarify"),
]


def render_chat_message_item(
    msg: dict[str, Any],
    token: str | None = None,
    allow_feedback: bool = True,
    key_prefix: str = "chat",
) -> None:
    """Render a clean user or assistant chat bubble with citations and feedback controls."""
    role = msg.get("role", "assistant")
    msg_id = msg.get("id", "tmp")
    is_user = role == "user"

    with st.chat_message("user" if is_user else "assistant"):
        if is_user:
            st.markdown(
                "<span class='pill pill-indigo'>You</span>",
                unsafe_allow_html=True,
            )
            st.markdown(msg.get("content", ""))
            return

        answer_mode = msg.get("answer_mode", "study_material")
        response_mode = str(msg.get("response_mode", "explain_concept")).replace("_", " ").title()
        difficulty = msg.get("difficulty_level", "Intermediate")
        status_val = msg.get("generation_status", "completed")

        mode_pill = (
            "<span class='pill pill-indigo'>Study Materials</span>"
            if answer_mode == "study_material"
            else "<span class='pill pill-violet'>General AI Tutor</span>"
        )
        style_pill = f"<span class='pill pill-slate'>{response_mode} · {difficulty}</span>"
        st.markdown(f"{mode_pill}{style_pill}", unsafe_allow_html=True)

        if status_val in ("ollama_unavailable", "timeout", "error"):
            st.warning("Local AI model response could not complete cleanly. Details are shown below.")

        body_text = (msg.get("content") or "").strip()
        if not body_text:
            body_text = "No response text was returned for this message. Please try rephrasing or retrying."
        st.markdown(body_text)

        if answer_mode == "general_ai":
            st.caption("ℹ️ General AI mode includes broader subject knowledge outside your uploaded notes.")

        citations = msg.get("citations") or []
        if citations:
            render_citations_list(citations, key_prefix=f"{key_prefix}_{msg_id}")

        if allow_feedback and token and isinstance(msg_id, int):
            sent_map = st.session_state.get("tutor_feedback_sent") or {}
            existing_fb = sent_map.get(str(msg_id))
            if existing_fb:
                st.caption(f"✓ Feedback noted: **{existing_fb.replace('_', ' ').title()}**")
            else:
                cols = st.columns(len(FEEDBACK_BUTTONS))
                for col, (fb_key, fb_label) in zip(cols, FEEDBACK_BUTTONS):
                    with col:
                        if st.button(
                            fb_label,
                            key=f"{key_prefix}_fb_{msg_id}_{fb_key}",
                            use_container_width=True,
                        ):
                            resp = submit_tutor_feedback(token, msg_id, fb_key)
                            if handle_api_auth_error(resp):
                                return
                            if resp.get("ok"):
                                sent_map[str(msg_id)] = fb_key
                                st.session_state["tutor_feedback_sent"] = sent_map
                                st.rerun()
                            else:
                                st.error(resp.get("error") or "Failed to submit feedback.")
