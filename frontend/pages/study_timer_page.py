"""Streamlit Study Timer, Pause/Resume/Complete Controls, and Manual Session Logging Page."""

import streamlit as st

from frontend.components.ui_helpers import handle_api_auth_error, require_auth_guard
from frontend.utils.api_client import (
    complete_study_session,
    get_study_session_history,
    get_study_session_summary,
    get_subject_topics,
    get_subjects,
    log_manual_study_session,
    pause_study_session,
    resume_study_session,
    start_study_session,
)


def render_study_timer_page() -> None:
    """Render server-accounted Study Timer and explicit Manual Study Log."""
    if not require_auth_guard("Study Timer"):
        return

    token = st.session_state["access_token"]
    st.title("⏱️ Study Timer & Session Tracker")
    st.write(
        "Track study effort with server timestamps or log offline study manually. "
        "Note: study duration tracks effort separately from measured assessment mastery."
    )

    sum_resp = get_study_session_summary(token)
    if handle_api_auth_error(sum_resp):
        return
    if not sum_resp.get("reachable"):
        st.error(sum_resp.get("error") or "Backend server unreachable.")
        return

    summary = sum_resp.get("data") or {}
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Today's Confirmed Study", f"{summary.get('today_confirmed_minutes', 0)} min")
    m2.metric("Today Timer / Manual", f"{summary.get('today_timer_minutes', 0)}m / {summary.get('today_manual_minutes', 0)}m")
    m3.metric("Weekly Total", f"{summary.get('week_confirmed_minutes', 0)} / {summary.get('weekly_target_minutes', 420)} min")
    m4.metric("Completed Sessions", summary.get("total_sessions_completed", 0))

    for msg in (summary.get("feedback_messages") or []):
        st.caption(f"• {msg}")

    subj_resp = get_subjects(token)
    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []
    subj_map = {s["name"]: s["id"] for s in subjects}

    active = summary.get("active_session")
    st.divider()

    if active is not None:
        sid = active["id"]
        elapsed_secs = int(active.get("live_elapsed_seconds", 0))
        mins, secs = divmod(elapsed_secs, 60)
        with st.container(border=True):
            st.subheader(f"Active Timer Session #{sid} — `{active['status'].upper()}`")
            st.metric("Server-Verified Elapsed Time", f"{mins}m {secs:02d}s")
            st.caption(
                f"Subject: {active.get('subject_name') or 'General'} | "
                f"Topic: {active.get('topic_name') or 'General'}"
            )
            c1, c2, c3 = st.columns(3)
            with c1:
                if active["status"] == "active":
                    if st.button("Pause Timer", key=f"timer_pause_{sid}", use_container_width=True):
                        pr = pause_study_session(token, sid)
                        if not handle_api_auth_error(pr) and pr.get("ok"):
                            st.rerun()
                else:
                    if st.button("Resume Timer", type="primary", key=f"timer_resume_{sid}", use_container_width=True):
                        rr = resume_study_session(token, sid)
                        if not handle_api_auth_error(rr) and rr.get("ok"):
                            st.rerun()
            with c2:
                if st.button("Finish & Confirm Session", type="primary", key=f"timer_done_{sid}", use_container_width=True):
                    cr = complete_study_session(token, sid, {"mark_activity_completed": True})
                    if not handle_api_auth_error(cr):
                        if cr.get("ok"):
                            st.success(f"Confirmed {cr['data']['duration_minutes']} min study session.")
                            st.rerun()
                        else:
                            st.error(cr.get("error") or "Could not complete session.")
            with c3:
                if st.button("Refresh Elapsed", key=f"timer_refresh_{sid}", use_container_width=True):
                    st.rerun()
    else:
        with st.container(border=True):
            st.subheader("Start New Study Timer")
            c1, c2, c3 = st.columns(3)
            with c1:
                t_subj = st.selectbox("Subject", options=["General"] + list(subj_map.keys()), key="timer_subj")
                t_subj_id = None if t_subj == "General" else subj_map[t_subj]
            with c2:
                top_opts: dict[str, int | None] = {"General": None}
                if t_subj_id is not None:
                    tr = get_subject_topics(token, t_subj_id)
                    if tr.get("ok") and isinstance(tr.get("data"), dict):
                        for t in tr["data"].get("topics") or []:
                            top_opts[t["name"]] = t["id"]
                t_top = st.selectbox("Topic", options=list(top_opts.keys()), key="timer_top")
            with c3:
                planned_min = st.number_input("Planned Duration (min)", min_value=5, max_value=180, value=25, step=5, key="timer_plan_min")
            t_notes = st.text_input("Session Goal Note (Optional)", key="timer_notes")
            if st.button("Start Study Timer", type="primary", key="timer_start_btn"):
                sr = start_study_session(
                    token,
                    {
                        "subject_id": t_subj_id,
                        "topic_id": top_opts[t_top],
                        "planned_minutes": int(planned_min),
                        "notes": t_notes.strip() or None,
                    },
                )
                if not handle_api_auth_error(sr):
                    if sr.get("ok"):
                        st.rerun()
                    else:
                        st.error(sr.get("error") or "Failed to start timer.")

    with st.expander("Log Completed Offline / Manual Study Session", expanded=False):
        m_c1, m_c2, m_c3 = st.columns(3)
        with m_c1:
            man_subj = st.selectbox("Subject", options=["General"] + list(subj_map.keys()), key="man_subj")
            man_subj_id = None if man_subj == "General" else subj_map[man_subj]
        with m_c2:
            man_dur = st.number_input("Confirmed Study Minutes", min_value=1, max_value=360, value=30, step=5, key="man_dur")
        with m_c3:
            man_notes = st.text_input("Notes", key="man_notes")
        if st.button("Record Manual Study Session", key="man_submit_btn"):
            mr = log_manual_study_session(
                token,
                {
                    "subject_id": man_subj_id,
                    "duration_minutes": int(man_dur),
                    "notes": man_notes.strip() or None,
                },
            )
            if not handle_api_auth_error(mr):
                if mr.get("ok"):
                    st.success(f"Logged {mr['data']['duration_minutes']} min manual study session.")
                    st.rerun()
                else:
                    st.error(mr.get("error") or "Failed to log manual session.")

    st.divider()
    hist_resp = get_study_session_history(token)
    if not handle_api_auth_error(hist_resp) and hist_resp.get("ok"):
        rows = hist_resp.get("data") or []
        st.subheader(f"Recent Study Sessions ({len(rows)})")
        if not rows:
            st.caption("No recorded study sessions yet.")
        for r in rows[:10]:
            mode_badge = "⏱️ Timer" if r["entry_mode"] == "timer" else "📝 Manual"
            st.write(
                f"- #{r['id']} {mode_badge} · `{r['status']}` · **{r['duration_minutes']} min** · "
                f"{r.get('subject_name') or 'General'}"
            )
