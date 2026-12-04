"""Streamlit Study Progress & In-App Reminders Overview Page."""

import streamlit as st

from frontend.components.ui_helpers import handle_api_auth_error, navigate_to, require_auth_guard
from frontend.utils.api_client import (
    get_reminders,
    get_study_progress_overview,
    update_reminder,
)


def render_study_progress_page() -> None:
    """Render unified Study Progress metrics and deduplicated In-App Reminders."""
    if not require_auth_guard("Study Progress"):
        return

    token = st.session_state["access_token"]
    st.title("📊 Study Progress & Reminders")

    prog_resp = get_study_progress_overview(token)
    if handle_api_auth_error(prog_resp):
        return
    if not prog_resp.get("reachable"):
        st.error(prog_resp.get("error") or "Backend server unreachable.")
        return

    prog = prog_resp.get("data") or {}
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Today's Study Time", f"{prog.get('completed_study_minutes_today', 0)} / {prog.get('daily_goal_minutes', 60)}m")
    c2.metric("Weekly Target Progress", f"{prog.get('completed_study_minutes_week', 0)} / {prog.get('weekly_target_minutes', 420)}m")
    c3.metric("Planned Activities Done", f"{prog.get('completed_activities_count', 0)} / {prog.get('completed_activities_count', 0) + prog.get('pending_activities_count', 0)}")
    c4.metric("Average Goal Progress", f"{prog.get('average_goal_progress', 0.0):.1f}%")

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Practice Completed", prog.get("practice_sessions_completed", 0))
    c6.metric("Revisions Completed", prog.get("revisions_completed_count", 0))
    c7.metric("Revisions Due", prog.get("revisions_due_count", 0))
    c8.metric("Resources Studied", prog.get("resources_completed_count", 0))

    for hl in (prog.get("feedback_highlights") or []):
        st.info(hl)

    # Chart breakdown using lazy pandas/plotly import so cold Streamlit AppTest stays fast
    import pandas as pd
    import plotly.express as px

    chart_df = pd.DataFrame(
        [
            {"Metric": "Completed Activities", "Count": prog.get("completed_activities_count", 0)},
            {"Metric": "Pending Activities", "Count": prog.get("pending_activities_count", 0)},
            {"Metric": "Missed Activities", "Count": prog.get("missed_activities_count", 0)},
            {"Metric": "Practice Sessions", "Count": prog.get("practice_sessions_completed", 0)},
            {"Metric": "Revisions Completed", "Count": prog.get("revisions_completed_count", 0)},
            {"Metric": "Resources Studied", "Count": prog.get("resources_completed_count", 0)},
        ]
    )
    fig = px.bar(chart_df, x="Metric", y="Count", title="Learning Activity Breakdown (Persisted Records)")
    st.plotly_chart(fig, use_container_width=True)

    st.divider()
    st.subheader("In-App Study Reminders")
    rem_resp = get_reminders(token)
    if not handle_api_auth_error(rem_resp) and rem_resp.get("ok"):
        rdata = rem_resp.get("data") or {}
        st.caption(rdata.get("in_app_only_notice", ""))
        rems = rdata.get("reminders") or []
        if not rems:
            st.success("All caught up — no pending in-app reminders right now.")
        for r in rems:
            rid = r["id"]
            with st.container(border=True):
                rc1, rc2 = st.columns([4, 2])
                with rc1:
                    badge = "🔴 Overdue" if r.get("is_overdue") else "🔔 Upcoming"
                    st.markdown(f"**{badge} · {r['title']}**")
                    st.caption(r["message"])
                with rc2:
                    b1, b2 = st.columns(2)
                    with b1:
                        if st.button("Complete", key=f"rem_done_{rid}", use_container_width=True):
                            ur = update_reminder(token, rid, "completed")
                            if not handle_api_auth_error(ur) and ur.get("ok"):
                                st.rerun()
                    with b2:
                        if st.button("Dismiss", key=f"rem_dis_{rid}", use_container_width=True):
                            ur = update_reminder(token, rid, "dismissed")
                            if not handle_api_auth_error(ur) and ur.get("ok"):
                                st.rerun()
