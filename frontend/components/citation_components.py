"""Reusable Streamlit citation renderers for grounded RAG AI Tutor responses."""

from typing import Any

import streamlit as st


def render_citations_list(citations: list[dict[str, Any]], key_prefix: str = "msg") -> None:
    """Render validated source citations with page metadata and deletion-aware state."""
    if not citations:
        return
    with st.expander(f"Sources & Citations ({len(citations)})", expanded=False):
        for idx, cit in enumerate(citations):
            label = cit.get("citation_label", f"S{idx + 1}")
            title = cit.get("document_title", "Study Material")
            score = cit.get("similarity_score")
            score_txt = f" | Relevance: {score:.2f}" if isinstance(score, (int, float)) else ""
            if cit.get("source_deleted"):
                st.caption(f"**[{label}] {title}** — Source deleted")
                st.info(cit.get("excerpt") or "[Source document deleted by student]")
                continue

            page_info = (
                f"Page {cit.get('page_range') or cit.get('page_number')}"
                if (cit.get("page_range") or cit.get("page_number"))
                else "Study Notes"
            )
            heading = f" | {cit['section_heading']}" if cit.get("section_heading") else ""
            st.markdown(f"**[{label}] {title}** — {page_info}{heading}{score_txt}")
            st.caption(cit.get("excerpt", ""))
            if idx < len(citations) - 1:
                st.divider()
