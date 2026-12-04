"""Streamlit Study Progress, Advanced Analytics & In-App Reminders Page."""

import streamlit as st

from frontend.components.performance_components import apply_chart_theme
from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    render_page_header,
    require_auth_guard,
)
from frontend.utils.api_client import (
    get_mentor_overview,
    get_reminders,
    get_study_progress_overview,
    update_reminder,
)


def render_study_progress_page() -> None:
    """Render unified Study Progress metrics, advanced Plotly analytics, and deduplicated reminders."""
    if not require_auth_guard("Study Progress"):
        return

    token = st.session_state["access_token"]
    render_page_header(
        "📈 Study Progress & Analytics",
        "Track study consistency, practice accuracy, planned vs completed time, and active reminders.",
    )

    prog_resp = get_study_progress_overview(token)
    if handle_api_auth_error(prog_resp):
        return
    if not prog_resp.get("reachable"):
        st.error(prog_resp.get("error") or "Backend server unreachable.")
        return

    prog = prog_resp.get("data") or {}
    mentor_resp = get_mentor_overview(token)
    mentor_ov = mentor_resp.get("data") if mentor_resp.get("ok") and isinstance(mentor_resp.get("data"), dict) else {}
    analytics = mentor_ov.get("analytics") or {}

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Today's Study Time", f"{prog.get('completed_study_minutes_today', 0)} / {prog.get('daily_goal_minutes', 60)}m")
    c2.metric("Weekly Target Progress", f"{prog.get('completed_study_minutes_week', 0)} / {prog.get('weekly_target_minutes', 420)}m")
    c3.metric("Planned Activities Done", f"{prog.get('completed_activities_count', 0)} / {prog.get('completed_activities_count', 0) + prog.get('pending_activities_count', 0)}")
    c4.metric("Study Consistency (7d)", f"{analytics.get('study_consistency_days_last_7', 0)} / 7 days")

    c5, c6, c7, c8 = st.columns(4)
    c5.metric("Average Goal Progress", f"{prog.get('average_goal_progress', 0.0):.1f}%")
    c6.metric("Practice Completed", prog.get("practice_sessions_completed", 0))
    c7.metric("Revisions Completed", prog.get("revisions_completed_count", 0))
    c8.metric("Resources Studied", prog.get("resources_completed_count", 0))

    for hl in (prog.get("feedback_highlights") or []):
        st.info(hl)

    st.caption(
        "Note: Study hours measure learning effort and consistency cleanly separated from evaluated diagnostic/practice accuracy."
    )

    import pandas as pd
    import plotly.express as px

    ch_col1, ch_col2 = st.columns(2)
    with ch_col1:
        pvsc = analytics.get("planned_vs_completed_weekly") or {"planned_minutes": 0, "completed_minutes": 0}
        time_df = pd.DataFrame(
            [
                {"Category": "Planned (Window)", "Minutes": pvsc.get("planned_minutes", 0)},
                {"Category": "Confirmed Completed (7d)", "Minutes": pvsc.get("completed_minutes", 0)},
            ]
        )
        fig_time = px.bar(
            time_df,
            x="Category",
            y="Minutes",
            color="Category",
            title="Planned vs Completed Study Time",
            color_discrete_sequence=["#4F46E5", "#0D9488"],
        )
        apply_chart_theme(fig_time, height=320, showlegend=False)
        st.plotly_chart(fig_time, use_container_width=True)

    with ch_col2:
        p_trend = analytics.get("practice_trend") or []
        if p_trend:
            pt_df = pd.DataFrame(p_trend)
            fig_pt = px.line(
                pt_df,
                x="session_id",
                y="score_percentage",
                markers=True,
                hover_data=["subject", "topic", "difficulty"],
                title="Adaptive Practice Score Trend (%)",
            )
            fig_pt.update_traces(line_color="#4F46E5", line_width=2.5, marker_size=8)
            fig_pt.update_yaxes(range=[0, 105])
            apply_chart_theme(fig_pt, height=320, showlegend=False)
            st.plotly_chart(fig_pt, use_container_width=True)
        else:
            chart_df = pd.DataFrame(
                [
                    {"Metric": "Completed Activities", "Count": prog.get("completed_activities_count", 0)},
                    {"Metric": "Pending Activities", "Count": prog.get("pending_activities_count", 0)},
                    {"Metric": "Missed Activities", "Count": prog.get("missed_activities_count", 0)},
                    {"Metric": "Revisions Completed", "Count": prog.get("revisions_completed_count", 0)},
                    {"Metric": "Resources Studied", "Count": prog.get("resources_completed_count", 0)},
                ]
            )
            fig = px.bar(
                chart_df,
                x="Metric",
                y="Count",
                title="Learning Activity Breakdown (Persisted Records)",
                color_discrete_sequence=["#4F46E5"],
            )
            apply_chart_theme(fig, height=320, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

    ind_counts = analytics.get("difficulty_indicator_counts") or {}
    if ind_counts:
        ind_df = pd.DataFrame([{"Indicator": k, "Topics": v} for k, v in ind_counts.items()])
        fig_ind = px.bar(
            ind_df,
            x="Indicator",
            y="Topics",
            color="Indicator",
            title="Topic Learning Difficulty Indicators (AI Mentor)",
            color_discrete_map={
                "On track": "#0D9488",
                "Needs attention": "#D97706",
                "Needs additional support": "#E11D48",
                "Insufficient evidence": "#64748B",
            },
        )
        apply_chart_theme(fig_ind, height=300, showlegend=False)
        st.plotly_chart(fig_ind, use_container_width=True)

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
