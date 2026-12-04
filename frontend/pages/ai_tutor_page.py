"""Personalized RAG AI Tutor modern chat interface integrated with Adaptive Mentor Strategy."""

import streamlit as st

from frontend.components.chat_components import render_chat_message_item
from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    render_page_header,
    require_auth_guard,
)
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


def _on_conv_selector_change() -> None:
    """Sync active_conversation_id only when the user manually picks a conversation."""
    selected = st.session_state.get("tutor_conv_id_select")
    st.session_state["active_conversation_id"] = selected
    st.session_state["_tutor_last_synced_conv_id"] = selected


def render_ai_tutor_page() -> None:
    """Render a clean, responsive AI Tutor chat workspace with collapsed advanced controls."""
    if not require_auth_guard("AI Tutor"):
        return

    token = st.session_state["access_token"]
    render_page_header(
        "🤖 AI Tutor",
        "Ask academic questions grounded in your uploaded study notes or in General AI mode.",
    )

    status_resp = get_tutor_status(token)
    if handle_api_auth_error(status_resp):
        return
    if not status_resp.get("reachable"):
        st.error(status_resp.get("error") or "Backend server unreachable.")
        return

    tutor_status = status_resp.get("data") if status_resp.get("ok") else {}
    ollama_ok = bool(tutor_status.get("ollama_available") and tutor_status.get("model_available"))
    indexed_docs_cnt = int(tutor_status.get("indexed_documents_count", 0) or 0)
    indexed_chunks_cnt = int(tutor_status.get("indexed_chunks_count", 0) or 0)
    model_name = tutor_status.get("model_configured", "qwen2.5:3b")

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
    indexed_docs = (docs_resp.get("data") or {}).get("documents", []) if docs_resp.get("ok") else []
    doc_label_to_id = {f"{d['title']} (#{d['id']})": d["id"] for d in indexed_docs}

    conv_list_resp = list_conversations(token)
    conversations = (conv_list_resp.get("data") or {}).get("conversations", []) if conv_list_resp.get("ok") else []
    conv_by_id: dict[int, dict] = {int(c["id"]): c for c in conversations if "id" in c}

    # Compact status bar + quick navigation
    status_pill = (
        f"<span class='pill pill-teal'>● Ollama Online · {model_name}</span>"
        if ollama_ok
        else f"<span class='pill pill-amber'>● Ollama Offline · {model_name}</span>"
    )
    index_pill = f"<span class='pill pill-indigo'>📚 {indexed_docs_cnt} Study Docs · {indexed_chunks_cnt} Chunks</span>"
    top_l, top_r1, top_r2, top_r3 = st.columns([3.2, 1.0, 1.0, 1.1])
    with top_l:
        st.markdown(f"{status_pill} {index_pill}", unsafe_allow_html=True)
    with top_r1:
        if st.button("+ New Chat", use_container_width=True, key="tutor_new_chat_btn"):
            st.session_state["active_conversation_id"] = None
            st.rerun()
    with top_r2:
        if st.button("History", use_container_width=True, key="tutor_go_history_btn"):
            navigate_to("Chat History")
            st.rerun()
    with top_r3:
        if st.button("Upload Notes", use_container_width=True, key="tutor_go_docs"):
            navigate_to("My Study Materials")
            st.rerun()

    if not ollama_ok:
        st.warning(
            tutor_status.get("status_message")
            or f"Local model `{model_name}` appears offline. Start Ollama before sending questions."
        )

    # Synchronize conversation selectbox BEFORE widget instantiation so newly created chats never vanish on rerun.
    active_conv_id = st.session_state.get("active_conversation_id")
    conv_opt_ids: list[int | None] = [None] + [int(c["id"]) for c in conversations[:25]]
    if active_conv_id is not None and active_conv_id not in conv_opt_ids:
        conv_opt_ids.append(active_conv_id)

    if (
        st.session_state.get("_tutor_last_synced_conv_id") != active_conv_id
        or "tutor_conv_id_select" not in st.session_state
        or st.session_state.get("tutor_conv_id_select") not in conv_opt_ids
    ):
        st.session_state["tutor_conv_id_select"] = active_conv_id if active_conv_id in conv_opt_ids else None
        st.session_state["_tutor_last_synced_conv_id"] = st.session_state["tutor_conv_id_select"]

    def _format_conv_opt(cid: int | None) -> str:
        if cid is None:
            return "➕ New Conversation"
        c = conv_by_id.get(cid)
        if not c:
            return f"Conversation #{cid}"
        title = str(c.get("title") or "Untitled Chat").strip()
        short_title = title[:42] + ("…" if len(title) > 42 else "")
        return f"{short_title} ({c.get('message_count', 0)} msgs)"

    # Essential Chat Bar (accessible conversation picker + answer mode switch)
    bar_c1, bar_c2 = st.columns([2.2, 2.0])
    with bar_c1:
        st.selectbox(
            "Conversation",
            options=conv_opt_ids,
            format_func=_format_conv_opt,
            key="tutor_conv_id_select",
            on_change=_on_conv_selector_change,
        )
    with bar_c2:
        default_mode_idx = 0 if indexed_docs_cnt > 0 else 1
        answer_mode_label = st.radio(
            "Answer Mode",
            options=["Study Material Mode (RAG)", "General AI Tutor Mode"],
            index=default_mode_idx,
            key="tutor_answer_mode_radio",
            horizontal=True,
        )
        answer_mode_val = (
            "study_material"
            if answer_mode_label.startswith("Study Material")
            else "general_ai"
        )

    active_conv_id = st.session_state.get("active_conversation_id")

    # Advanced Settings collapsed by default for a clean chat workspace
    strat_resp = get_mentor_strategy(token)
    mentor_strat = strat_resp.get("data") if strat_resp.get("ok") and isinstance(strat_resp.get("data"), dict) else None

    with st.expander("⚙️ Advanced Tutor Settings & Study Scope", expanded=False):
        if mentor_strat:
            ms_mode = mentor_strat.get("recommended_response_mode")
            ms_diff = mentor_strat.get("recommended_difficulty")
            mc1, mc2 = st.columns([3.5, 1.5])
            with mc1:
                st.caption(
                    f"🧭 Mentor Strategy: **{mentor_strat.get('strategy_title')}** "
                    f"({mentor_strat.get('recommended_response_mode_label')}, {ms_diff})"
                )
            with mc2:
                if st.button("Apply Mentor Mode", use_container_width=True, key="apply_mentor_strat_btn"):
                    if ms_mode in response_mode_map:
                        st.session_state["tutor_response_mode_select"] = ms_mode
                    if ms_diff in ("Beginner", "Intermediate", "Advanced"):
                        st.session_state["tutor_difficulty_select"] = ms_diff
                    st.rerun()

        c3_a, c3_b = st.columns(2)
        with c3_a:
            resp_keys = list(response_mode_map.keys())
            if st.session_state.get("tutor_response_mode_select") not in resp_keys:
                st.session_state["tutor_response_mode_select"] = resp_keys[0]
            sel_resp_key = st.selectbox(
                "Response Style",
                options=resp_keys,
                format_func=lambda k: response_mode_map.get(k, k),
                key="tutor_response_mode_select",
            )
        with c3_b:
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
            if st.session_state.get("tutor_scope_topic") not in topic_map:
                st.session_state["tutor_scope_topic"] = "All Topics"
            scope_topic_label = st.selectbox(
                "Scope: Topic",
                options=list(topic_map.keys()),
                key="tutor_scope_topic",
            )
            scope_topic_id = topic_map[scope_topic_label]
        with sc3:
            selected_doc_labels = st.multiselect(
                "Scope: Specific Documents",
                options=list(doc_label_to_id.keys()),
                key="tutor_scope_docs",
            )
            selected_doc_ids = [doc_label_to_id[lbl] for lbl in selected_doc_labels] or None

        if active_conv_id is not None:
            if st.button("🗑️ Delete Active Conversation", key="tutor_del_chat_btn"):
                del_r = delete_conversation(token, active_conv_id)
                if not handle_api_auth_error(del_r) and del_r.get("ok"):
                    st.session_state["active_conversation_id"] = None
                    st.rerun()

    # Load and display conversation messages cleanly
    messages: list[dict] = []
    if active_conv_id is not None:
        detail_resp = get_conversation_detail(token, active_conv_id)
        if handle_api_auth_error(detail_resp):
            return
        if detail_resp.get("ok") and isinstance(detail_resp.get("data"), dict):
            messages = detail_resp["data"].get("messages") or []
        elif detail_resp.get("status_code") == 404:
            st.session_state["active_conversation_id"] = None
            st.session_state["tutor_conv_id_select"] = None
            st.session_state["_tutor_last_synced_conv_id"] = None
            active_conv_id = None
        elif not detail_resp.get("ok"):
            st.error(detail_resp.get("error") or "Could not load conversation messages.")

    if not messages:
        with st.container(border=True):
            st.markdown("**Start a Study Conversation**")
            if indexed_docs_cnt == 0 and answer_mode_val == "study_material":
                st.caption(
                    "You haven't uploaded study materials yet. Upload PDF/DOCX/TXT notes on **Study Materials** "
                    "or switch the Answer Mode above to **General AI Tutor Mode** to start right away."
                )
            elif answer_mode_val == "study_material":
                st.caption(
                    "Ask any question about your uploaded materials below. Answers stay strictly grounded in your "
                    "indexed notes with verified `[S#]` citations."
                )
            else:
                st.caption(
                    "General AI Tutor Mode is active — ask any academic concept question for tailored step-by-step explanations."
                )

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

        # Render the submitted student message immediately so feedback is instantaneous
        render_chat_message_item(
            {"id": "pending_user", "role": "user", "content": cleaned},
            token=None,
            allow_feedback=False,
            key_prefix="tutor_pending",
        )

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
            with st.chat_message("assistant"):
                with st.spinner("Generating explanation with your AI Tutor..."):
                    ask_resp = ask_tutor(token, payload)
        finally:
            st.session_state["tutor_is_generating"] = False

        if handle_api_auth_error(ask_resp):
            return
        if ask_resp.get("ok") and isinstance(ask_resp.get("data"), dict):
            res_data = ask_resp["data"]
            new_conv_id = res_data.get("conversation_id")
            st.session_state["active_conversation_id"] = new_conv_id
            st.rerun()
        else:
            st.error(
                ask_resp.get("error")
                or "Unable to generate a tutor response right now. Check that Ollama is running and try again."
            )
