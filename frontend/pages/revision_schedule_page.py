"""Streamlit Spaced Repetition Revision Schedule and Recall Rating Page."""

import streamlit as st

from frontend.components.revision_components import render_revision_card
from frontend.components.ui_helpers import handle_api_auth_error, require_auth_guard
from frontend.utils.api_client import (
    complete_revision,
    get_due_revisions,
    get_revision_history,
    get_subject_topics,
    get_subjects,
    schedule_revision,
)


def render_revision_schedule_page() -> None:
    """Render Spaced Repetition due, overdue, upcoming revisions and recall ratings."""
    if not require_auth_guard("Revision Schedule"):
        return

    token = st.session_state["access_token"]
    st.title("🔁 Spaced Repetition Revision Schedule")

    due_resp = get_due_revisions(token)
    if handle_api_auth_error(due_resp):
        return
    if not due_resp.get("reachable"):
        st.error(due_resp.get("error") or "Backend server unreachable.")
        return

    data = due_resp.get("data") or {}
    if data.get("advisory_note"):
        st.info(data["advisory_note"])

    subj_resp = get_subjects(token)
    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []
    subj_map = {s["name"]: s["id"] for s in subjects}

    with st.expander("Schedule a Topic for Spaced Repetition", expanded=False):
        if subj_map:
            r_subj = st.selectbox("Subject", options=list(subj_map.keys()), key="rev_add_subj")
            t_resp = get_subject_topics(token, subj_map[r_subj])
            t_map = {}
            if t_resp.get("ok") and isinstance(t_resp.get("data"), dict):
                for t in t_resp["data"].get("topics") or []:
                    t_map[t["name"]] = t["id"]
            if t_map:
                r_top = st.selectbox("Topic", options=list(t_map.keys()), key="rev_add_top")
                if st.button("Add Topic to Revision Schedule", type="primary", key="rev_add_btn"):
                    sr = schedule_revision(token, t_map[r_top])
                    if not handle_api_auth_error(sr):
                        if sr.get("ok"):
                            st.success(f"Scheduled **{r_top}** (Next review: {sr['data']['next_review_date']}).")
                            st.rerun()
                        else:
                            st.error(sr.get("error") or "Could not schedule topic.")

    overdue = data.get("overdue") or []
    due_today = data.get("due_today") or []
    upcoming = data.get("upcoming") or []

    def _render_actionable_list(items: list[dict], section_key: str) -> None:
        for sched in items:
            rid = sched["id"]
            with st.container(border=True):
                c1, c2 = st.columns([3, 3])
                with c1:
                    render_revision_card(sched, key_prefix=section_key)
                with c2:
                    cols = st.columns(4)
                    for col, rating in zip(cols, ("Again", "Hard", "Good", "Easy")):
                        with col:
                            if st.button(rating, key=f"{section_key}_rate_{rid}_{rating}", use_container_width=True):
                                cr = complete_revision(token, rid, rating)
                                if not handle_api_auth_error(cr):
                                    if cr.get("ok"):
                                        st.success(
                                            f"Recorded **{rating}** — Next review scheduled for {cr['data']['next_review_date']}."
                                        )
                                        st.rerun()
                                    else:
                                        st.error(cr.get("error") or "Could not complete review.")

    st.subheader(f"Overdue Revisions ({len(overdue)})")
    if not overdue:
        st.caption("No overdue revisions right now.")
    else:
        _render_actionable_list(overdue, "overdue")

    st.subheader(f"Due Today ({len(due_today)})")
    if not due_today:
        st.caption("No topic reviews due today.")
    else:
        _render_actionable_list(due_today, "due")

    st.divider()
    st.subheader(f"Upcoming Revisions ({len(upcoming)})")
    if not upcoming:
        st.caption("No future revision schedules queued yet. Schedule topics above!")
    else:
        for sched in upcoming[:10]:
            with st.container(border=True):
                render_revision_card(sched, key_prefix="upcoming")

    st.divider()
    hist_resp = get_revision_history(token)
    if not handle_api_auth_error(hist_resp) and hist_resp.get("ok"):
        history = hist_resp.get("data") or []
        st.subheader(f"Revision History ({len(history)})")
        for h in history[:10]:
            t_lbl = h.get("topic_name") or f"Topic #{h['topic_id']}"
            st.write(
                f"- {h['review_date']} · **{t_lbl}** · "
                f"Rated **{h['rating']}** (Interval {h['previous_interval_days']}d → {h['next_interval_days']}d)"
            )
