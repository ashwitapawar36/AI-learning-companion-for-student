"""Streamlit page for Academic Goals creation, category progress tracking, editing, and deletion."""

from datetime import date, timedelta

import streamlit as st

from frontend.components.ui_helpers import handle_api_auth_error, navigate_to, require_auth_guard
from frontend.utils.api_client import (
    create_goal,
    delete_goal,
    get_subject_topics,
    get_subjects,
    list_goals,
    update_goal,
)

GOAL_CATEGORY_LABELS = {
    "improve_subject": "Improve Subject Knowledge",
    "complete_topic": "Complete a Topic",
    "exam_prep": "Prepare for Examination",
    "improve_score": "Improve Assessment Score",
    "revise_subject": "Revise a Subject",
    "learn_concept": "Learn a New Concept",
    "complete_materials": "Complete Uploaded Study Materials",
}


def render_academic_goals_page() -> None:
    """Render Academic Goals management page backed by PostgreSQL."""
    if not require_auth_guard("Academic Goals"):
        return

    token = st.session_state["access_token"]
    st.title("🎯 Academic Goals")
    st.write(
        "Set clear study goals with target dates, priorities, and target scores. "
        "Progress is computed automatically from real assessments, planned tasks, resources, or confirmed study time."
    )

    subj_resp = get_subjects(token)
    if handle_api_auth_error(subj_resp):
        return
    if not subj_resp.get("reachable"):
        st.error(subj_resp.get("error") or "Backend server unreachable.")
        return

    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []
    if not subjects:
        st.warning("No subjects found.")
        return
    subj_map = {s["name"]: s["id"] for s in subjects}

    with st.expander("Create New Academic Goal", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            g_title = st.text_input("Goal Title", max_chars=200, key="goal_create_title")
            g_cat = st.selectbox(
                "Goal Category",
                options=list(GOAL_CATEGORY_LABELS.keys()),
                format_func=lambda k: GOAL_CATEGORY_LABELS.get(k, k),
                key="goal_create_cat",
            )
            sel_subj = st.selectbox("Subject", options=list(subj_map.keys()), key="goal_create_subj")
            sel_subj_id = subj_map[sel_subj]
            top_resp = get_subject_topics(token, sel_subj_id)
            topic_opts: dict[str, int | None] = {"Entire Subject": None}
            if top_resp.get("ok") and isinstance(top_resp.get("data"), dict):
                for t in top_resp["data"].get("topics") or []:
                    topic_opts[t["name"]] = t["id"]
            sel_top = st.selectbox("Topic (Optional)", options=list(topic_opts.keys()), key="goal_create_topic")

        with c2:
            g_priority = st.selectbox("Priority", options=["high", "medium", "low"], index=1, key="goal_create_prio")
            g_target_date = st.date_input(
                "Target Completion Date",
                value=date.today() + timedelta(days=14),
                min_value=date.today(),
                key="goal_create_date",
            )
            g_target_score = st.number_input(
                "Target Assessment Score (% — optional)",
                min_value=0.0,
                max_value=100.0,
                value=80.0,
                step=5.0,
                key="goal_create_score",
            )
            g_desc = st.text_area("Description (Optional)", max_chars=1000, key="goal_create_desc")

        if st.button("Create Academic Goal", type="primary", key="goal_create_submit"):
            if len(g_title.strip()) < 2:
                st.warning("Please enter a goal title (at least 2 characters).")
            else:
                payload = {
                    "title": g_title.strip(),
                    "description": g_desc.strip() or None,
                    "category": g_cat,
                    "subject_id": sel_subj_id,
                    "topic_id": topic_opts[sel_top],
                    "target_date": g_target_date.isoformat(),
                    "target_score": g_target_score if g_cat in ("improve_score", "improve_subject", "exam_prep") else None,
                    "priority": g_priority,
                }
                res = create_goal(token, payload)
                if handle_api_auth_error(res):
                    return
                if res.get("ok"):
                    st.success(f"Created goal **{res['data']['title']}**.")
                    st.rerun()
                else:
                    st.error(res.get("error") or "Failed to create goal.")

    st.divider()
    goals_resp = list_goals(token)
    if handle_api_auth_error(goals_resp):
        return
    if not goals_resp.get("ok"):
        st.error(goals_resp.get("error") or "Unable to load goals.")
        return

    goals = (goals_resp.get("data") or {}).get("goals") or []
    if not goals:
        st.info("No academic goals created yet. Add your first goal above to drive study plan prioritization.")
        return

    active_goals = [g for g in goals if g["status"] != "completed"]
    completed_goals = [g for g in goals if g["status"] == "completed"]

    st.subheader(f"Active & Paused Goals ({len(active_goals)})")
    for g in active_goals:
        gid = g["id"]
        with st.container(border=True):
            c1, c2, c3 = st.columns([3.5, 2, 2.5])
            with c1:
                st.markdown(f"**{g['title']}** (`{g['priority'].upper()}` · `{g['status']}`)")
                scope = g.get("subject_name") or f"Subject #{g['subject_id']}"
                if g.get("topic_name"):
                    scope += f" → {g['topic_name']}"
                st.caption(
                    f"{GOAL_CATEGORY_LABELS.get(g['category'], g['category'])} | {scope} | "
                    f"Target: {g.get('target_date') or 'Flexible'}"
                )
                if g.get("progress_explanation"):
                    st.caption(f"Progress ({g.get('progress_source')}): {g['progress_explanation']}")
            with c2:
                pct = float(g.get("progress_percentage", 0.0))
                st.progress(min(1.0, max(0.0, pct / 100.0)), text=f"{pct:.1f}%")
            with c3:
                b1, b2, b3 = st.columns(3)
                with b1:
                    if st.button("Complete", key=f"goal_done_{gid}", use_container_width=True):
                        r = update_goal(token, gid, {"status": "completed", "manual_completed": True})
                        if not handle_api_auth_error(r) and r.get("ok"):
                            st.rerun()
                with b2:
                    next_st = "active" if g["status"] == "paused" else "paused"
                    lbl = "Resume" if g["status"] == "paused" else "Pause"
                    if st.button(lbl, key=f"goal_pause_{gid}", use_container_width=True):
                        r = update_goal(token, gid, {"status": next_st})
                        if not handle_api_auth_error(r) and r.get("ok"):
                            st.rerun()
                with b3:
                    if st.button("Delete", key=f"goal_del_{gid}", use_container_width=True):
                        st.session_state[f"confirm_del_goal_{gid}"] = True

            if st.session_state.get(f"confirm_del_goal_{gid}"):
                st.warning(f"Delete goal **{g['title']}**?")
                d1, d2, _ = st.columns([1.2, 1.2, 4])
                with d1:
                    if st.button("Confirm Delete", type="primary", key=f"goal_del_yes_{gid}"):
                        dr = delete_goal(token, gid)
                        st.session_state.pop(f"confirm_del_goal_{gid}", None)
                        if not handle_api_auth_error(dr) and dr.get("ok"):
                            st.rerun()
                with d2:
                    if st.button("Cancel", key=f"goal_del_no_{gid}"):
                        st.session_state.pop(f"confirm_del_goal_{gid}", None)
                        st.rerun()

    if completed_goals:
        st.divider()
        st.subheader(f"Completed Goals ({len(completed_goals)})")
        for g in completed_goals:
            with st.container(border=True):
                st.markdown(f"✅ **{g['title']}** — 100.0% (`{g.get('subject_name')}`)")
                if st.button("Reopen Goal", key=f"goal_reopen_{g['id']}"):
                    r = update_goal(token, g["id"], {"status": "active", "manual_completed": False})
                    if not handle_api_auth_error(r) and r.get("ok"):
                        st.rerun()
