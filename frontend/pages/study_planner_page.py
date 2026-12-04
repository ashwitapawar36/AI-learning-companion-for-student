"""Streamlit My Study Planner page: Today's Schedule, Availability, Generator, and Rescheduling."""

from datetime import date, timedelta

import streamlit as st

from frontend.components.study_plan_components import (
    render_activity_status_badge,
    render_priority_badge,
    render_topic_priorities_panel,
)
from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    render_page_header,
    require_auth_guard,
)
from frontend.utils.api_client import (
    apply_study_plan_reschedule,
    delete_study_plan,
    generate_study_plan,
    get_study_availability,
    get_study_plan_detail,
    get_subjects,
    get_today_study_plan,
    get_topic_priorities,
    list_goals,
    list_study_plans,
    preview_study_plan_reschedule,
    update_study_availability,
    update_study_plan_activity,
)


def render_study_planner_page() -> None:
    """Render Intelligent Study Planner workspace."""
    if not require_auth_guard("My Study Planner"):
        return

    token = st.session_state["access_token"]
    render_page_header(
        "📅 My Study Planner",
        "Organize daily study sessions around your goals, weekly availability, and topic priorities.",
    )

    today_resp = get_today_study_plan(token)
    if handle_api_auth_error(today_resp):
        return
    if not today_resp.get("reachable"):
        st.error(today_resp.get("error") or "Backend server unreachable.")
        return

    avail_resp = get_study_availability(token)
    plans_resp = list_study_plans(token)
    goals_resp = list_goals(token, status_filter="active")
    subj_resp = get_subjects(token)

    avail = avail_resp.get("data") if avail_resp.get("ok") else {}
    plans = (plans_resp.get("data") or {}).get("plans", []) if plans_resp.get("ok") else []
    goals = (goals_resp.get("data") or {}).get("goals", []) if goals_resp.get("ok") else []
    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []

    tab_today, tab_plans, tab_avail, tab_prio = st.tabs(
        ["Today's Activities", "Generate & Manage Plans", "Study Availability", "Topic Priorities"]
    )

    with tab_today:
        tdata = today_resp.get("data") or {}
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("Available Today", f"{tdata.get('available_minutes_today', 0)} min")
        m2.metric("Planned Today", f"{tdata.get('planned_minutes_today', 0)} min")
        m3.metric("Completed Today", f"{tdata.get('completed_minutes_today', 0)} min")
        m4.metric("Remaining Capacity", f"{tdata.get('remaining_minutes_today', 0)} min")

        overdue = tdata.get("overdue_activities") or []
        if overdue:
            st.warning(f"You have {len(overdue)} overdue activity(ies) from earlier days. Consider running Adaptive Rescheduling.")

        today_acts = tdata.get("activities") or []
        if not today_acts:
            st.info("No study activities scheduled for today yet. Generate a Daily or Weekly Plan in the next tab.")
        else:
            for act in today_acts:
                aid = act["id"]
                with st.container(border=True):
                    c1, c2, c3 = st.columns([4, 1.5, 2.5])
                    with c1:
                        st.markdown(
                            f"**Slot #{act['slot_order']} — {act['title']}** "
                            f"({render_priority_badge(act['priority_label'])})"
                        )
                        st.caption(
                            f"{act.get('subject_name', '')} | {act['activity_type'].replace('_', ' ').title()} | "
                            f"{act['estimated_minutes']} min | {act['reason']}"
                        )
                        if act.get("resource_unavailable"):
                            st.caption("⚠️ Original uploaded source document was deleted.")
                    with c2:
                        st.markdown(f"**{render_activity_status_badge(act['status'])}**")
                    with c3:
                        b1, b2 = st.columns(2)
                        with b1:
                            if act["status"] != "completed":
                                if st.button("Mark Done", key=f"today_done_{aid}", use_container_width=True):
                                    r = update_study_plan_activity(token, aid, {"status": "completed"})
                                    if not handle_api_auth_error(r) and r.get("ok"):
                                        st.rerun()
                        with b2:
                            if act["status"] == "pending":
                                if st.button("Mark Missed", key=f"today_miss_{aid}", use_container_width=True):
                                    r = update_study_plan_activity(token, aid, {"status": "missed"})
                                    if not handle_api_auth_error(r) and r.get("ok"):
                                        st.rerun()

    with tab_plans:
        with st.expander("Generate New Personalized Study Plan", expanded=True):
            c1, c2 = st.columns(2)
            with c1:
                plan_type = st.selectbox(
                    "Plan Type",
                    options=["weekly", "daily", "custom", "exam_prep", "revision"],
                    key="plan_gen_type",
                )
                custom_title = st.text_input("Plan Title (Optional)", max_chars=200, key="plan_gen_title")
                goal_opts: dict[str, int | None] = {"All Active Goals": None}
                for g in goals:
                    goal_opts[f"#{g['id']} {g['title']}"] = g["id"]
                sel_goal = st.selectbox("Focus Goal", options=list(goal_opts.keys()), key="plan_gen_goal")
            with c2:
                subj_opts = {s["name"]: s["id"] for s in subjects}
                sel_subj_names = st.multiselect(
                    "Filter Subjects (Optional — empty includes all)",
                    options=list(subj_opts.keys()),
                    key="plan_gen_subjs",
                )
                start_d = st.date_input("Start Date", value=date.today(), key="plan_gen_start")
                default_end = start_d if plan_type == "daily" else start_d + timedelta(days=6)
                end_d = st.date_input("End Date", value=default_end, min_value=start_d, key="plan_gen_end")
                include_ai = st.checkbox("Include optional AI summary (Ollama if online)", value=True, key="plan_gen_ai")

            if st.button("Generate Study Plan", type="primary", key="plan_gen_submit"):
                with st.spinner("Computing topic priorities and building feasible study schedule..."):
                    g_resp = generate_study_plan(
                        token,
                        {
                            "plan_type": plan_type,
                            "title": custom_title.strip() or None,
                            "goal_id": goal_opts[sel_goal],
                            "subject_ids": [subj_opts[n] for n in sel_subj_names] or None,
                            "start_date": start_d.isoformat(),
                            "end_date": end_d.isoformat(),
                            "include_ai_summary": include_ai,
                        },
                    )
                if handle_api_auth_error(g_resp):
                    return
                if g_resp.get("ok"):
                    st.session_state["selected_plan_id"] = g_resp["data"]["id"]
                    st.success(f"Generated plan **{g_resp['data']['title']}** ({g_resp['data']['planned_total_minutes']} min).")
                    st.rerun()
                else:
                    st.error(g_resp.get("error") or "Plan generation failed.")

        st.divider()
        if not plans:
            st.info("No study plans generated yet.")
        else:
            plan_labels = {
                f"#{p['id']} — {p['title']} (v{p['version']} | {p['completed_activities']}/{p['total_activities']} done)": p["id"]
                for p in plans
            }
            cur_pid = st.session_state.get("selected_plan_id")
            p_keys = list(plan_labels.keys())
            p_idx = next((i for i, k in enumerate(p_keys) if plan_labels[k] == cur_pid), 0)
            chosen_lbl = st.selectbox("Select Study Plan to Inspect", options=p_keys, index=p_idx, key="plan_pick_select")
            chosen_pid = plan_labels[chosen_lbl]
            st.session_state["selected_plan_id"] = chosen_pid

            det_resp = get_study_plan_detail(token, chosen_pid)
            if det_resp.get("ok"):
                plan = det_resp["data"]
                if plan.get("capacity_warning"):
                    st.warning(plan["capacity_warning"])
                if plan.get("summary_text"):
                    st.info(f"{plan['summary_text']} _(Source: {plan.get('explanation_source')})_")

                r1, r2 = st.columns([2, 1])
                with r1:
                    if st.button("Preview Adaptive Reschedule", key=f"resched_prev_{chosen_pid}"):
                        pr = preview_study_plan_reschedule(token, chosen_pid)
                        if not handle_api_auth_error(pr) and pr.get("ok"):
                            st.rerun()
                with r2:
                    if st.button("Delete Plan", key=f"plan_del_{chosen_pid}"):
                        dr = delete_study_plan(token, chosen_pid)
                        if not handle_api_auth_error(dr) and dr.get("ok"):
                            st.session_state["selected_plan_id"] = None
                            st.rerun()

                pending = plan.get("pending_reschedule_json")
                if pending:
                    changes = pending.get("changes") or []
                    with st.container(border=True):
                        st.markdown(f"**Proposed Reschedule Preview (based on Plan v{pending.get('base_version')})**")
                        if not changes:
                            st.caption("No adjustments needed right now.")
                        else:
                            for ch in changes:
                                st.write(
                                    f"- **{ch['title']}**: {ch['action']} "
                                    f"({ch.get('from_date')} -> {ch.get('to_date')}, "
                                    f"{ch.get('old_minutes')} -> {ch.get('new_minutes')} min) — _{ch['reason']}_"
                                )
                        a1, a2, _ = st.columns([1.2, 1.2, 4])
                        with a1:
                            if st.button("Accept Reschedule", type="primary", key=f"resched_acc_{chosen_pid}"):
                                ar = apply_study_plan_reschedule(
                                    token,
                                    chosen_pid,
                                    {"action": "accept", "expected_version": plan["version"]},
                                )
                                if not handle_api_auth_error(ar) and ar.get("ok"):
                                    st.success("Applied schedule updates while preserving completed & manual tasks.")
                                    st.rerun()
                        with a2:
                            if st.button("Reject", key=f"resched_rej_{chosen_pid}"):
                                rr = apply_study_plan_reschedule(
                                    token,
                                    chosen_pid,
                                    {"action": "reject", "expected_version": plan["version"]},
                                )
                                if not handle_api_auth_error(rr) and rr.get("ok"):
                                    st.rerun()

                for act in plan.get("activities") or []:
                    aid = act["id"]
                    with st.container(border=True):
                        c1, c2, c3 = st.columns([4, 1.5, 2])
                        with c1:
                            edit_tag = " ✏️ Manual" if act.get("is_manually_edited") else ""
                            st.markdown(
                                f"**{act['scheduled_date']} (Slot {act['slot_order']}) — {act['title']}**{edit_tag}"
                            )
                            st.caption(
                                f"{act.get('subject_name', '')} · {act['estimated_minutes']} min · {act['reason']}"
                            )
                        with c2:
                            st.markdown(render_activity_status_badge(act["status"]))
                        with c3:
                            new_st = st.selectbox(
                                "Status",
                                options=["pending", "in_progress", "completed", "missed", "skipped"],
                                index=["pending", "in_progress", "completed", "missed", "skipped"].index(act["status"]),
                                key=f"plan_act_st_{aid}",
                                label_visibility="collapsed",
                            )
                            if st.button("Save", key=f"plan_act_save_{aid}"):
                                ur = update_study_plan_activity(
                                    token,
                                    aid,
                                    {"status": new_st, "expected_plan_version": plan["version"]},
                                )
                                if not handle_api_auth_error(ur) and ur.get("ok"):
                                    st.rerun()

    with tab_avail:
        st.subheader("Configure Weekly & Weekday Study Availability")
        st.caption(
            f"Synced with your Phase 1/2 Learning Profile Daily Study Goal ({avail.get('profile_daily_study_goal', 60)} min). "
            "Breaks default to excluding from pure learning time unless toggled."
        )
        c1, c2 = st.columns(2)
        with c1:
            wkday_min = st.number_input("Weekday Daily Minutes", min_value=0, max_value=720, value=int(avail.get("weekday_minutes", 60)), step=15, key="av_wkday")
            wkend_min = st.number_input("Weekend Daily Minutes", min_value=0, max_value=720, value=int(avail.get("weekend_minutes", 90)), step=15, key="av_wkend")
            max_sess = st.number_input("Max Session Duration (min)", min_value=10, max_value=240, value=int(avail.get("max_session_minutes", 45)), step=5, key="av_max_sess")
            break_min = st.number_input("Preferred Break Duration (min)", min_value=0, max_value=60, value=int(avail.get("break_minutes", 5)), step=5, key="av_break")
        with c2:
            days_sel = st.multiselect(
                "Available Days of Week",
                options=["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
                default=avail.get("available_days") or ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
                key="av_days",
            )
            sess_sel = st.multiselect(
                "Preferred Study Windows",
                options=["morning", "afternoon", "evening", "night"],
                default=avail.get("preferred_sessions") or ["evening"],
                key="av_sessions",
            )
            tz_val = st.text_input("Timezone (IANA, e.g. UTC, Asia/Kolkata)", value=avail.get("timezone_name", "UTC"), key="av_tz")
            breaks_count = st.checkbox("Subtract breaks from available study budget", value=bool(avail.get("breaks_count_toward_budget", False)), key="av_breaks_cnt")

        if st.button("Save Study Availability", type="primary", key="av_save_btn"):
            up = update_study_availability(
                token,
                {
                    "weekday_minutes": int(wkday_min),
                    "weekend_minutes": int(wkend_min),
                    "available_days": days_sel,
                    "preferred_sessions": sess_sel or ["evening"],
                    "max_session_minutes": int(max_sess),
                    "break_minutes": int(break_min),
                    "breaks_count_toward_budget": breaks_count,
                    "timezone_name": tz_val.strip() or "UTC",
                    "sync_profile_daily_goal": True,
                },
            )
            if not handle_api_auth_error(up):
                if up.get("ok"):
                    st.success(f"Saved! Max weekly capacity: {up['data']['max_weekly_capacity_minutes']} min.")
                    st.rerun()
                else:
                    st.error(up.get("error") or "Invalid availability configuration.")

    with tab_prio:
        prio_resp = get_topic_priorities(token)
        if not handle_api_auth_error(prio_resp) and prio_resp.get("ok"):
            render_topic_priorities_panel(prio_resp.get("data") or [])
