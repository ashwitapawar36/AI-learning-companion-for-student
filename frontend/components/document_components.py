"""Reusable Streamlit UI components for study material status, cards, and chunk previews."""

from typing import Any

import streamlit as st

STATUS_BADGE_MAP = {
    "Indexed": "🟢 Indexed",
    "Processing": "🟡 Processing",
    "Uploaded": "🔵 Uploaded",
    "Failed": "🔴 Failed",
}


def format_file_size(size_bytes: int) -> str:
    """Format file byte sizes into KB or MB strings cleanly."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    return f"{size_bytes / (1024 * 1024):.2f} MB"


def render_document_status_badge(status_str: str) -> str:
    """Return human-readable icon + label for document ingestion status."""
    return STATUS_BADGE_MAP.get(status_str, status_str)


def render_document_preview_box(preview_data: dict[str, Any]) -> None:
    """Render extracted chunk previews for a selected study material."""
    title = preview_data.get("title", "Study Material")
    total = preview_data.get("total_chunks", 0)
    chunks = preview_data.get("chunks") or []
    st.markdown(f"#### Chunk Preview — {title} ({total} total chunks)")
    if not chunks:
        st.info("No indexed text chunks are available for preview yet.")
        return
    for chunk in chunks:
        page_label = (
            f"Page {chunk.get('page_range') or chunk.get('page_number')}"
            if (chunk.get("page_range") or chunk.get("page_number"))
            else "Notes section"
        )
        heading = f" | {chunk['section_heading']}" if chunk.get("section_heading") else ""
        header = (
            f"Chunk #{chunk['chunk_index'] + 1} — {page_label}{heading} "
            f"({chunk.get('token_count', 0)} tokens)"
        )
        with st.expander(header, expanded=(chunk["chunk_index"] == 0)):
            st.write(chunk.get("chunk_text", ""))
