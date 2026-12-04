"""Personalized RAG AI Tutor chat workspace integrated with Adaptive Mentor Strategy."""

import streamlit as st

from frontend.components.chat_components import render_chat_message_item
from frontend.components.ui_helpers import handle_api_auth_error, navigate_to, require_auth_guard
from frontend.utils.api_client import (
    ask_tutor,
    delete_conversation,
    get_conversation_detail,
    get_mentor_strategy,
    get_subject_topics,
    get_subjects,
    get_tutor_modes,
    get_tutor_status,
    list_conversations,
    list_documents,
)

DEFAULT_RESPONSE_MODE_OPTIONS = {
    "explain_concept": "Explain Concept",
    "simple_language": "Simple Language",
    "step_by_step": "Step-by-Step Guide",
    "summarize_notes": "Summarize Notes",
    "key_points": "Key Bullet Points",
    "exam_revision": "Exam Revision",
    "example_analogy": "Examples & Analogies",
    "practice_check": "Practice Check",
}


def render_ai_tutor_page() -> None:
    """Render the interactive Personalized AI Tutor chat interface."""
    if not require_auth_guard("AI Tutor"):
        return

    token = st.session_state["access_token"]
    st.title("🤖 Personalized AI Tutor")

    status_resp = get_tutor_status(token)
    if handle_api_auth_error(status_resp):
        return
    if not status_resp.get("reachable"):
        st.error(status_resp.get("error") or "Backend server unreachable.")
        return

    tutor_status = status_resp.get("data") if status_resp.get("ok") else {}
    ollama_ok = bool(tutor_status.get("ollama_available") and tutor_status.get("model_available"))
    indexed_docs_cnt = tutor_status.get("indexed_documents_count", 0)
    indexed_chunks_cnt = tutor_status.get("indexed_chunks_count", 0)

    s1, s2, s3 = st.columns([2.2, 1.5, 1.3])
    with s1:
        if ollama_ok:
            st.success(f"Ollama Online — `{tutor_status.get('model_configured', 'qwen2.5:3b')}`")
        else:
            st.warning(tutor_status.get("status_message") or "Local Ollama model offline.")
    with s2:
        st.info(f"Study Index: **{indexed_docs_cnt}** doc(s) / **{indexed_chunks_cnt}** chunks")
    with s3:
        if st.button("Upload Study Notes →", use_container_width=True, key="tutor_go_docs"):
            navigate_to("My Study Materials")
            st.rerun()

    # Load mentor strategy seamlessly (non-blocking deterministic endpoint)
    strat_resp = get_mentor_strategy(token)
    mentor_strat = strat_resp.get("data") if strat_resp.get("ok") and isinstance(strat_resp.get("data"), dict) else None
    if mentor_strat:
        ms_mode = mentor_strat.get("recommended_response_mode")
        ms_diff = mentor_strat.get("recommended_difficulty")
        mc1, mc2 = st.columns([4, 1.4])
        with mc1:
            st.caption(
                f"🧭 **Mentor Suggested Strategy:** {mentor_strat.get('strategy_title')} — "
                f"Mode `{mentor_strat.get('recommended_response_mode_label')}`, Difficulty `{ms_diff}`"
            )
        with mc2:
            if st.button("Apply Mentor Mode", use_container_width=True, key="apply_mentor_strat_btn"):
                if ms_mode in DEFAULT_RESPONSE_MODE_OPTIONS:
                    st.session_state["tutor_response_mode_select"] = ms_mode
                if ms_diff in ("Beginner", "Intermediate", "Advanced"):
                    st.session_state["tutor_difficulty_select"] = ms_diff
                st.rerun()

    # Honor one-time suggested mode forwarded from AI Mentor page
    fwd_mode = st.session_state.pop("mentor_suggested_mode", None)
    if fwd_mode in DEFAULT_RESPONSE_MODE_OPTIONS:
        st.session_state["tutor_response_mode_select"] = fwd_mode
    fwd_diff = st.session_state.pop("mentor_suggested_difficulty", None)
    if fwd_diff in ("Beginner", "Intermediate", "Advanced"):
        st.session_state["tutor_difficulty_select"] = fwd_diff

    modes_resp = get_tutor_modes(token)
    response_mode_map = dict(DEFAULT_RESPONSE_MODE_OPTIONS)
    if modes_resp.get("ok") and isinstance(modes_resp.get("data"), dict):
        rm_list = modes_resp["data"].get("response_modes") or []
        if rm_list:
            response_mode_map = {m["key"]: m["label"] for m in rm_list}

    subj_resp = get_subjects(token)
    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []
    subject_map = {s["name"]: s["id"] for s in subjects}

    docs_resp = list_documents(token, status_filter="Indexed")
    indexed_docs = (
        (docs_resp.get("data") or {}).get("documents", [])
        if docs_resp.get("ok")
        else []
    )
    doc_label_to_id = {f"{d['title']} (#{d['id']})": d["id"] for d in indexed_docs}

    conv_list_resp = list_conversations(token)
    conversations = (
        (conv_list_resp.get("data") or {}).get("conversations", [])
        if conv_list_resp.get("ok")
        else []
    )

    with st.expander("Tutor Controls & Study Scope", expanded=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            conv_options: dict[str, int | None] = {"➕ New Conversation": None}
            for c in conversations[:20]:
                conv_options[f"#{c['id']} — {c['title']} ({c['message_count']} msgs)"] = c["id"]

            active_id = st.session_state.get("active_conversation_id")
            default_conv_idx = 0
            option_keys = list(conv_options.keys())
            for idx, lbl in enumerate(option_keys):
                if conv_options[lbl] == active_id:
                    default_conv_idx = idx
                    break
            selected_conv_label = st.selectbox(
                "Conversation Session",
                options=option_keys,
                index=default_conv_idx,
                key="tutor_conv_select",
            )
            selected_conv_id = conv_options[selected_conv_label]
            st.session_state["active_conversation_id"] = selected_conv_id

            cb1, cb2 = st.columns(2)
            with cb1:
                if st.button("New Chat", use_container_width=True, key="tutor_new_chat_btn"):
                    st.session_state["active_conversation_id"] = None
                    st.rerun()
            with cb2:
                if selected_conv_id is not None and st.button("Delete Chat", use_container_width=True, key="tutor_del_chat_btn"):
                    del_r = delete_conversation(token, selected_conv_id)
                    if not handle_api_auth_error(del_r) and del_r.get("ok"):
                        st.session_state["active_conversation_id"] = None
                        st.rerun()

        with c2:
            answer_mode_label = st.radio(
                "Answer Grounding Mode",
                options=["Study Material Mode (Strict RAG)", "General AI Tutor Mode"],
                index=0,
                key="tutor_answer_mode_radio",
            )
            answer_mode_val = (
                "study_material"
                if answer_mode_label.startswith("Study Material")
                else "general_ai"
            )

        with c3:
            resp_keys = list(response_mode_map.keys())
            if st.session_state.get("tutor_response_mode_select") not in resp_keys:
                st.session_state["tutor_response_mode_select"] = resp_keys[0]
            sel_resp_key = st.selectbox(
                "Response Style",
                options=resp_keys,
                format_func=lambda k: response_mode_map.get(k, k),
                key="tutor_response_mode_select",
            )
            diff_choice = st.selectbox(
                "Explanation Difficulty",
                options=["Auto (Learning Profile)", "Beginner", "Intermediate", "Advanced"],
                key="tutor_difficulty_select",
            )
            diff_override = None if diff_choice.startswith("Auto") else diff_choice

        sc1, sc2, sc3 = st.columns(3)
        with sc1:
            scope_subj_label = st.selectbox(
                "Scope: Subject",
                options=["All Subjects"] + list(subject_map.keys()),
                key="tutor_scope_subject",
            )
            scope_subj_id = None if scope_subj_label == "All Subjects" else subject_map[scope_subj_label]
        with sc2:
            topic_map: dict[str, int | None] = {"All Topics": None}
            if scope_subj_id is not None:
                top_resp = get_subject_topics(token, scope_subj_id)
                if top_resp.get("ok") and isinstance(top_resp.get("data"), dict):
                    for t in top_resp["data"].get("topics") or []:
                        topic_map[t["name"]] = t["id"]
            scope_topic_label = st.selectbox(
                "Scope: Topic",
                options=list(topic_map.keys()),
                key="tutor_scope_topic",
            )
            scope_topic_id = topic_map[scope_topic_label]
        with sc3:
            selected_doc_labels = st.multiselect(
                "Scope: Specific Study Document(s)",
                options=list(doc_label_to_id.keys()),
                key="tutor_scope_docs",
            )
            selected_doc_ids = [doc_label_to_id[lbl] for lbl in selected_doc_labels] or None

    st.divider()

    # Load and display conversation transcript
    active_conv_id = st.session_state.get("active_conversation_id")
    messages: list[dict] = []
    if active_conv_id is not None:
        detail_resp = get_conversation_detail(token, active_conv_id)
        if handle_api_auth_error(detail_resp):
            return
        if detail_resp.get("ok") and isinstance(detail_resp.get("data"), dict):
            messages = detail_resp["data"].get("messages") or []
            st.caption(f"Active conversation: **{detail_resp['data'].get('title')}**")
        elif detail_resp.get("status_code") == 404:
            st.session_state["active_conversation_id"] = None

    if not messages:
        if indexed_docs_cnt == 0 and answer_mode_val == "study_material":
            st.info(
                "No indexed study materials found yet. Upload notes on **My Study Materials** or switch to **General AI Tutor Mode** to start chatting!"
            )
        else:
            st.info("Ask any academic question below. In **Study Material Mode**, answers include verified `[S#]` citations from your notes.")

    for msg in messages:
        render_chat_message_item(msg, token=token, allow_feedback=True, key_prefix="tutor")

    prompt = st.chat_input("Ask your AI Tutor a question...")
    if prompt:
        if st.session_state.get("tutor_is_generating"):
            st.warning("An answer is currently generating. Please wait a moment.")
            return
        cleaned = prompt.strip()
        if len(cleaned) < 2:
            st.warning("Please enter at least 2 characters.")
            return

        payload = {
            "question": cleaned,
            "conversation_id": active_conv_id,
            "answer_mode": answer_mode_val,
            "response_mode": sel_resp_key,
            "difficulty_override": diff_override,
            "subject_id": scope_subj_id,
            "topic_id": scope_topic_id,
            "document_ids": selected_doc_ids,
        }
        st.session_state["tutor_is_generating"] = True
        try:
            with st.spinner("Retrieving relevant notes and generating personalized explanation..."):
                ask_resp = ask_tutor(token, payload)
        finally:
            st.session_state["tutor_is_generating"] = False
        if handle_api_auth_error(ask_resp):
            return
        if ask_resp.get("ok") and isinstance(ask_resp.get("data"), dict):
            res_data = ask_resp["data"]
            st.session_state["active_conversation_id"] = res_data["conversation_id"]
            st.rerun()
        else:
            st.error(ask_resp.get("error") or "Tutor request failed.")
