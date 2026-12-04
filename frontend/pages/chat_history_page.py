"""Streamlit page for viewing, renaming, resuming, and deleting saved AI Tutor conversations."""

import streamlit as st

from frontend.components.chat_components import render_chat_message_item
from frontend.components.ui_helpers import handle_api_auth_error, navigate_to, require_auth_guard
from frontend.utils.api_client import (
    delete_conversation,
    get_conversation_detail,
    list_conversations,
    update_conversation,
)


def render_chat_history_page() -> None:
    """Render persistent conversation history management page."""
    if not require_auth_guard("Chat History"):
        return

    token = st.session_state["access_token"]
    st.title("💬 AI Tutor Chat History")
    st.write("Review past study conversations, inspect cited sources, rename threads, or resume any session in AI Tutor.")

    list_resp = list_conversations(token)
    if handle_api_auth_error(list_resp):
        return
    if not list_resp.get("reachable"):
        st.error(list_resp.get("error") or "Backend server unreachable.")
        return
    if not list_resp.get("ok"):
        st.error(list_resp.get("error") or "Unable to load chat history.")
        return

    conversations = (list_resp.get("data") or {}).get("conversations") or []
    if not conversations:
        st.info("You have not started any AI Tutor conversations yet.")
        if st.button("Start Chatting in AI Tutor →", type="primary", key="hist_start_tutor"):
            navigate_to("AI Tutor")
            st.rerun()
        return

    selected_view_id = st.session_state.get("history_view_conv_id")

    for conv in conversations:
        cid = conv["id"]
        with st.container(border=True):
            c1, c2, c3 = st.columns([4, 1.5, 2.5])
            with c1:
                st.markdown(f"**#{cid} — {conv['title']}**")
                scope_parts = [p for p in (conv.get("subject_name"), conv.get("topic_name")) if p]
                scope_str = " → ".join(scope_parts) if scope_parts else "All Study Materials"
                st.caption(f"Messages: {conv.get('message_count', 0)} | Scope: {scope_str}")
                if conv.get("last_message_preview"):
                    st.caption(f"Latest: {conv['last_message_preview']}")
            with c2:
                st.caption(f"Mode: `{conv.get('default_answer_mode', 'study_material')}`")
                st.caption(f"Level: `{conv.get('default_difficulty', 'Intermediate')}`")
            with c3:
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("Open", key=f"conv_open_{cid}", use_container_width=True):
                        st.session_state["active_conversation_id"] = cid
                        navigate_to("AI Tutor")
                        st.rerun()
                with b2:
                    if st.button("View", key=f"conv_view_{cid}", use_container_width=True):
                        st.session_state["history_view_conv_id"] = cid
                        selected_view_id = cid
                with b3:
                    if st.button("Delete", key=f"conv_del_{cid}", use_container_width=True):
                        st.session_state[f"confirm_del_conv_{cid}"] = True

            with st.expander("Rename Conversation", expanded=False):
                new_title = st.text_input(
                    "New Title",
                    value=conv["title"],
                    max_chars=200,
                    key=f"conv_rename_input_{cid}",
                )
                if st.button("Save Title", key=f"conv_rename_save_{cid}"):
                    upd = update_conversation(token, cid, {"title": new_title})
                    if handle_api_auth_error(upd):
                        return
                    if upd.get("ok"):
                        st.success("Conversation renamed.")
                        st.rerun()
                    else:
                        st.error(upd.get("error") or "Rename failed.")

            if st.session_state.get(f"confirm_del_conv_{cid}"):
                st.warning(f"Delete conversation **#{cid} ({conv['title']})** permanently?")
                y1, y2, _ = st.columns([1.2, 1.2, 4])
                with y1:
                    if st.button("Confirm Delete", type="primary", key=f"conv_del_yes_{cid}"):
                        dres = delete_conversation(token, cid)
                        st.session_state.pop(f"confirm_del_conv_{cid}", None)
                        if handle_api_auth_error(dres):
                            return
                        if dres.get("ok"):
                            if st.session_state.get("active_conversation_id") == cid:
                                st.session_state["active_conversation_id"] = None
                            if st.session_state.get("history_view_conv_id") == cid:
                                st.session_state["history_view_conv_id"] = None
                            st.success("Conversation deleted.")
                            st.rerun()
                        else:
                            st.error(dres.get("error") or "Failed to delete conversation.")
                with y2:
                    if st.button("Cancel", key=f"conv_del_no_{cid}"):
                        st.session_state.pop(f"confirm_del_conv_{cid}", None)
                        st.rerun()

    if selected_view_id is not None:
        st.divider()
        detail_resp = get_conversation_detail(token, selected_view_id)
        if detail_resp.get("ok") and isinstance(detail_resp.get("data"), dict):
            detail = detail_resp["data"]
            st.subheader(f"Transcript: {detail['title']}")
            for msg in detail.get("messages") or []:
                render_chat_message_item(msg, token=token, allow_feedback=True, key_prefix="hist")
            if st.button("Close Transcript", key="close_hist_transcript_btn"):
                st.session_state["history_view_conv_id"] = None
                st.rerun()
