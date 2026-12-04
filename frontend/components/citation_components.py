"""Reusable Streamlit citation renderers for grounded RAG AI Tutor responses."""

from typing import Any

import streamlit as st


def render_citations_list(citations: list[dict[str, Any]], key_prefix: str = "msg") -> None:
    """Render validated source citations with clean badges and excerpts."""
    if not citations:
        return
    with st.expander(f"📚 Sources & Citations ({len(citations)})", expanded=False):
        for idx, cit in enumerate(citations):
            label = cit.get("citation_label", f"S{idx + 1}")
            title = cit.get("document_title", "Study Material")
            score = cit.get("similarity_score")
            score_pill = (
                f"<span class='pill pill-teal'>Match {score:.0%}</span>"
                if isinstance(score, (int, float))
                else ""
            )
            if cit.get("source_deleted"):
                st.markdown(
                    f"<span class='pill pill-slate'>[{label}]</span> <strong>{title}</strong> "
                    "<span class='pill pill-amber'>Source Removed</span>",
                    unsafe_allow_html=True,
                )
                st.caption(cit.get("excerpt") or "[Source document removed by student]")
            else:
                page_info = (
                    f"Page {cit.get('page_range') or cit.get('page_number')}"
                    if (cit.get("page_range") or cit.get("page_number"))
                    else "Notes"
                )
                heading = f" · {cit['section_heading']}" if cit.get("section_heading") else ""
                st.markdown(
                    f"<span class='pill pill-indigo'>[{label}]</span> "
                    f"<strong>{title}</strong> "
                    f"<span class='pill pill-slate'>{page_info}{heading}</span> {score_pill}",
                    unsafe_allow_html=True,
                )
                excerpt = (cit.get("excerpt") or "").strip()
                if excerpt:
                    st.caption(f"“{excerpt}”")
            if idx < len(citations) - 1:
                st.divider()
