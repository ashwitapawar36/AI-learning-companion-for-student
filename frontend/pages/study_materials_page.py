"""Streamlit page for uploading, inspecting, reprocessing, and deleting study materials."""

import streamlit as st

from frontend.components.document_components import (
    format_file_size,
    render_document_preview_box,
    render_document_status_badge,
)
from frontend.components.ui_helpers import handle_api_auth_error, navigate_to, require_auth_guard
from frontend.utils.api_client import (
    delete_document,
    get_document_preview,
    get_subject_topics,
    get_subjects,
    list_documents,
    reprocess_document,
    upload_document,
)


def render_study_materials_page() -> None:
    """Render private study material upload and management workspace."""
    if not require_auth_guard("My Study Materials"):
        return

    token = st.session_state["access_token"]
    st.title("📚 My Study Materials")
    st.write(
        "Upload your private textbooks, lecture notes, and study guides (PDF, DOCX, or TXT up to 25 MB). "
        "Each file is cleaned, chunked, embedded with `BAAI/bge-small-en-v1.5`, and indexed privately in your personal vector store."
    )

    subj_resp = get_subjects(token)
    if handle_api_auth_error(subj_resp):
        return
    if not subj_resp.get("reachable"):
        st.error(subj_resp.get("error") or "Backend server unreachable.")
        return

    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []
    if not subjects:
        st.warning("No subjects are configured yet in the curriculum catalog.")
        return

    subject_labels = {s["name"]: s["id"] for s in subjects}

    with st.expander("Upload New Study Material", expanded=True):
        sel_subject_name = st.selectbox(
            "Subject",
            options=list(subject_labels.keys()),
            key="doc_upload_subject",
        )
        sel_subject_id = subject_labels[sel_subject_name]

        topics_resp = get_subject_topics(token, sel_subject_id)
        topic_options: dict[str, int | None] = {"General / Entire Subject": None}
        if topics_resp.get("ok") and isinstance(topics_resp.get("data"), dict):
            for t in topics_resp["data"].get("topics") or []:
                topic_options[t["name"]] = t["id"]

        sel_topic_name = st.selectbox(
            "Topic (Optional)",
            options=list(topic_options.keys()),
            key="doc_upload_topic",
        )
        custom_title = st.text_input(
            "Document Title (Optional — defaults to filename)",
            max_chars=200,
            key="doc_upload_title",
        )
        uploaded_file = st.file_uploader(
            "Choose a PDF, DOCX, or TXT file",
            type=["pdf", "docx", "txt"],
            key="doc_upload_file",
        )

        if st.button("Upload & Index Study Material", type="primary", key="doc_upload_submit"):
            if uploaded_file is None:
                st.warning("Please choose a PDF, DOCX, or TXT file first.")
            else:
                file_bytes = uploaded_file.getvalue()
                with st.spinner("Extracting, chunking, and indexing your study material locally..."):
                    up_resp = upload_document(
                        token=token,
                        filename=uploaded_file.name,
                        file_bytes=file_bytes,
                        subject_id=sel_subject_id,
                        topic_id=topic_options[sel_topic_name],
                        title=custom_title,
                    )
                if handle_api_auth_error(up_resp):
                    return
                if up_resp.get("ok"):
                    doc = up_resp["data"]
                    if doc.get("status") == "Indexed":
                        st.success(
                            f"Uploaded and indexed **{doc['title']}** ({doc.get('chunk_count', 0)} chunks ready for RAG)."
                        )
                    else:
                        st.warning(
                            f"Uploaded **{doc['title']}**, status: `{doc.get('status')}`. "
                            f"{doc.get('error_message') or ''}"
                        )
                else:
                    st.error(up_resp.get("error") or "Failed to upload study material.")

    st.divider()
    f1, f2, f3 = st.columns([2, 2, 1])
    with f1:
        filter_subj = st.selectbox(
            "Filter by Subject",
            options=["All Subjects"] + list(subject_labels.keys()),
            key="doc_filter_subject",
        )
    with f2:
        filter_status = st.selectbox(
            "Filter by Status",
            options=["All", "Indexed", "Processing", "Uploaded", "Failed"],
            key="doc_filter_status",
        )
    with f3:
        st.write("")
        st.write("")
        if st.button("Ask AI Tutor →", use_container_width=True, key="docs_go_tutor"):
            navigate_to("AI Tutor")
            st.rerun()

    docs_resp = list_documents(
        token=token,
        subject_id=None if filter_subj == "All Subjects" else subject_labels[filter_subj],
        status_filter=None if filter_status == "All" else filter_status,
    )
    if handle_api_auth_error(docs_resp):
        return
    if not docs_resp.get("ok"):
        st.error(docs_resp.get("error") or "Could not load your study materials.")
        return

    docs_data = docs_resp.get("data") or {}
    docs = docs_data.get("documents") or []
    st.subheader(f"Your Study Library ({len(docs)})")

    if not docs:
        st.info("You have not uploaded any study materials matching these filters yet.")
        return

    if st.session_state.get("doc_delete_notice"):
        notice = st.session_state.pop("doc_delete_notice")
        st.success(notice["message"])
        if notice.get("warning"):
            st.caption(f"Privacy note: {notice['warning']}")

    for doc in docs:
        doc_id = doc["id"]
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3.5, 1.5, 1.5, 2.5])
            with c1:
                st.markdown(f"**{doc['title']}**")
                scope_lbl = doc.get("subject_name") or f"Subject #{doc['subject_id']}"
                if doc.get("topic_name"):
                    scope_lbl += f" → {doc['topic_name']}"
                st.caption(
                    f"`{doc['original_filename']}` ({doc['file_type'].upper()}, {format_file_size(doc['file_size_bytes'])}) | {scope_lbl}"
                )
            with c2:
                st.markdown(f"**{render_document_status_badge(doc['status'])}**")
                if doc.get("page_count"):
                    st.caption(f"{doc['page_count']} page(s)")
            with c3:
                st.metric("Chunks", doc.get("chunk_count", 0))
            with c4:
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("Preview", key=f"doc_prev_{doc_id}", use_container_width=True):
                        st.session_state["preview_document_id"] = doc_id
                with b2:
                    if st.button("Reindex", key=f"doc_re_{doc_id}", use_container_width=True):
                        rep = reprocess_document(token, doc_id)
                        if handle_api_auth_error(rep):
                            return
                        if rep.get("ok"):
                            st.success(f"Reprocessed '{doc['title']}': {rep['data'].get('status')}.")
                            st.rerun()
                        else:
                            st.error(rep.get("error") or "Reprocess failed.")
                with b3:
                    confirm_key = f"confirm_del_doc_{doc_id}"
                    if st.button("Delete", key=f"doc_del_{doc_id}", use_container_width=True):
                        st.session_state[confirm_key] = True

            if doc.get("error_message"):
                st.error(f"Processing note: {doc['error_message']}")

            confirm_key = f"confirm_del_doc_{doc_id}"
            if st.session_state.get(confirm_key):
                st.warning(
                    f"Delete **{doc['title']}**? This permanently deletes the stored file, chunks, FAISS vectors, and citation excerpts."
                )
                y1, y2, _ = st.columns([1.2, 1.2, 4])
                with y1:
                    if st.button("Confirm Delete", type="primary", key=f"doc_del_yes_{doc_id}"):
                        dres = delete_document(token, doc_id)
                        st.session_state.pop(confirm_key, None)
                        if handle_api_auth_error(dres):
                            return
                        if dres.get("ok"):
                            if st.session_state.get("preview_document_id") == doc_id:
                                st.session_state["preview_document_id"] = None
                            st.session_state["doc_delete_notice"] = dres["data"]
                            st.rerun()
                        else:
                            st.error(dres.get("error") or "Deletion failed.")
                with y2:
                    if st.button("Cancel", key=f"doc_del_no_{doc_id}"):
                        st.session_state.pop(confirm_key, None)
                        st.rerun()

    preview_id = st.session_state.get("preview_document_id")
    if preview_id is not None:
        st.divider()
        prev_resp = get_document_preview(token, preview_id, limit=8)
        if prev_resp.get("ok"):
            render_document_preview_box(prev_resp["data"])
            if st.button("Close Preview", key="close_doc_preview_btn"):
                st.session_state["preview_document_id"] = None
                st.rerun()
        elif prev_resp.get("status_code") == 404:
            st.session_state["preview_document_id"] = None
