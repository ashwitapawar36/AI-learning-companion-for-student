"""Reusable Streamlit components for displaying curated, uploaded, and AI-recommended resources."""

from typing import Any

import streamlit as st

VERIFICATION_BADGES = {
    "verified": "✅ Verified",
    "unverified": "⚠️ Unverified",
    "source_deleted": "🗑️ Source Deleted",
}


def render_resource_badges(res: dict[str, Any]) -> str:
    """Format verification & provenance badges transparently."""
    src_map = {
        "curated_verified": "Official Docs / Curated",
        "student_document": "Your Study Material",
        "tutor_explanation": "Saved AI Tutor Answer",
        "student_custom": "Custom Student Link",
        "ai_generated": "AI Generated",
    }
    src_lbl = src_map.get(res.get("source_type", ""), res.get("source_type", "Resource"))
    ver_lbl = VERIFICATION_BADGES.get(res.get("verification_status", "unverified"), "Unverified")
    return f"{src_lbl} · {ver_lbl}"
