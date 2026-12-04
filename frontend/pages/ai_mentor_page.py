"""Dedicated AI Mentor page integrating learning state, difficulty indicators, strategy, check-in, and learning path."""

import streamlit as st

from frontend.components.ui_helpers import handle_api_auth_error, navigate_to, require_auth_guard
from frontend.utils.api_client import (
    clear_all_mentor_checkins,
    create_mentor_checkin,
    delete_mentor_checkin,
    generate_mentor_summary,
    get_mentor_overview,
    get_subjects,
    get_subject_topics,
    update_mentor_recommendation,
    update_mentor_strategy,
)

_MOOD_OPTIONS = [
    ("motivated", "Motivated"),
    ("confident", "Confident"),
    ("confused", "Confused"),
    ("overwhelmed", "Overwhelmed"),
    ("frustrated", "Frustrated"),
    ("tired", "Tired"),
]

_STRATEGY_OPTIONS = [
    ("auto", "Automatic (Recommended by Evidence)"),
    ("foundational_step_by_step", "Foundational Step-by-Step Scaffolding"),
    ("simpler_alternative_examples", "Plain-Language & Worked Example Support"),
    ("guided_practice_reinforcement", "Conceptual & Guided Practice Reinforcement"),
    ("deep_challenge_problem_solving", "Advanced Problem-Solving & Synthesis"),
    ("prerequisite_recovery", "Prerequisite Repair & Targeted Remediation"),
    ("exam_focused_revision", "High-Yield Exam & Spaced Recall Focus"),
    ("light_manageable_session", "Low-Friction Manageable Focus Block"),
]

_INDICATOR_PILL = {
    "Needs additional support": "pill-rose",
    "Needs attention": "pill-amber",
    "Insufficient evidence": "pill-slate",
    "On track": "pill-teal",
}


def render_ai_mentor_page() -> None:
    """Render the unified AI Mentor workspace with proactive coaching, check-ins, and learning path."""
    if not require_auth_guard("AI Mentor"):
        return

    token = st.session_state["access_token"]
    ov_resp = get_mentor_overview(token)
    if handle_api_auth_error(ov_resp):
        return
    if not ov_resp.get("ok"):
        st.error(ov_resp.get("error") or "Unable to load AI Mentor overview.")
        return

    ov = ov_resp["data"] or {}
    strategy = ov.get("teaching_strategy") or {}
    path = ov.get("learning_path") or {}
    analytics = ov.get("analytics") or {}
    recs = ov.get("top_recommendations") or []
    indicators = ov.get("all_difficulty_indicators") or []
    attention = ov.get("topics_needing_attention") or []
    active_checkin = ov.get("active_checkin")

    st.markdown(
        f"""
        <div class="hero-card">
            <div class="hero-title">Intelligent AI Mentor — {ov.get('student_name', 'Student')}</div>
            <p class="hero-subtitle">
                Status: <strong>{ov.get('overall_status_label', 'Active')}</strong> ·
                Active Strategy: <strong>{strategy.get('strategy_title', 'Guided Support')}</strong>
                ({strategy.get('recommended_session_minutes', 25)}-min blocks · {strategy.get('recommended_response_mode_label', '')})
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.caption(ov.get("heuristic_disclaimer", ""))

    # Top KPI strip
    c1, c2, c3, c4 = st.columns(4)
    diff_cnts = analytics.get("difficulty_indicator_counts") or {}
    with c1:
        st.metric("Topics Needing Support", len(attention))
    with c2:
        st.metric("Topics On Track", diff_cnts.get("On track", 0))
    with c3:
        st.metric("Study Days (Last 7d)", f"{analytics.get('study_consistency_days_last_7', 0)} / 7")
    with c4:
        st.metric("Proficient Path Topics", f"{path.get('completed_or_proficient_count', 0)} / {path.get('total_topics', 0)}")

    # Optional Natural-Language Summary (uses Ollama when available, deterministic fallback otherwise)
    sum_col1, sum_col2 = st.columns([4, 1.3])
    with sum_col1:
        st.subheader("Mentor Coaching Summary")
    with sum_col2:
        if st.button("Generate AI Summary", use_container_width=True, key="gen_mentor_summary_btn"):
            with st.spinner("Synthesizing personalized coaching summary..."):
                sum_resp = generate_mentor_summary(token)
            if not handle_api_auth_error(sum_resp) and sum_resp.get("ok"):
                st.session_state["mentor_summary_cache"] = sum_resp["data"]

    cached_sum = st.session_state.get("mentor_summary_cache")
    if isinstance(cached_sum, dict) and cached_sum.get("summary_text"):
        src_badge = (
            f"Generated via `{cached_sum.get('model_name')}`"
            if cached_sum.get("source") == "ollama"
            else "Deterministic Mentor Summary (Ollama offline / fast mode)"
        )
        st.info(f"{cached_sum['summary_text']}\n\n*{src_badge}*")
    else:
        for line in (ov.get("progress_feedback") or []):
            st.markdown(f"- {line}")

    tab_recs, tab_ind, tab_strat, tab_path = st.tabs(
        [
            f"Recommended Actions ({len(recs)})",
            f"Difficulty Indicators ({len(indicators)})",
            "Check-In & Teaching Strategy",
            f"Personalized Learning Path ({path.get('total_topics', 0)})",
        ]
    )

    with tab_recs:
        if not recs:
            st.success("All caught up! No urgent mentor action flags are active right now.")
        for rec in recs:
            prio_pill = "pill-rose" if rec["priority"] == "high" else ("pill-amber" if rec["priority"] == "medium" else "pill-slate")
            with st.container(border=True):
                st.markdown(
                    f"<span class='pill {prio_pill}'>{rec['priority'].upper()}</span> "
                    f"<strong>{rec['title']}</strong>",
                    unsafe_allow_html=True,
                )
                meta_parts = [p for p in (rec.get("subject_name"), rec.get("topic_name")) if p]
                if meta_parts:
                    st.caption(" · ".join(meta_parts))
                st.write(rec["reason"])
                st.caption(f"Evidence: {rec['evidence_summary']} · Next step: {rec['suggested_next_step']}")
                b1, b2, b3 = st.columns([2, 1, 1])
                with b1:
                    if st.button(f"Open {rec['target_page']}", type="primary", key=f"mrec_go_{rec['id']}", use_container_width=True):
                        navigate_to(rec["target_page"])
                        st.rerun()
                with b2:
                    if st.button("Mark Done", key=f"mrec_done_{rec['id']}", use_container_width=True):
                        u = update_mentor_recommendation(token, rec["id"], "completed")
                        if not handle_api_auth_error(u) and u.get("ok"):
                            st.rerun()
                with b3:
                    if st.button("Dismiss", key=f"mrec_dis_{rec['id']}", use_container_width=True):
                        u = update_mentor_recommendation(token, rec["id"], "dismissed")
                        if not handle_api_auth_error(u) and u.get("ok"):
                            st.rerun()

    with tab_ind:
        flt = st.selectbox(
            "Filter Indicator Level",
            options=["All Topics", "Needs additional support", "Needs attention", "Insufficient evidence", "On track"],
            key="mentor_ind_filter",
        )
        shown = indicators if flt == "All Topics" else [i for i in indicators if i["indicator_level"] == flt]
        if not shown:
            st.info(f"No topics currently match '{flt}'.")
        for ind in shown:
            pill_cls = _INDICATOR_PILL.get(ind["indicator_level"], "pill-slate")
            with st.container(border=True):
                st.markdown(
                    f"<span class='pill {pill_cls}'>{ind['indicator_level']}</span> "
                    f"<strong>{ind['topic_name']}</strong> <span class='pill pill-slate'>{ind['subject_name']}</span>",
                    unsafe_allow_html=True,
                )
                a_txt = f"{ind['assessment_accuracy']:.0f}%" if ind.get("assessment_accuracy") is not None else "Unassessed"
                p_txt = f"{ind['practice_accuracy']:.0f}%" if ind.get("practice_accuracy") is not None else "No practice"
                st.caption(
                    f"Diagnostic: {a_txt} ({ind['evidence_strength']} evidence) · Practice: {p_txt} · "
                    f"Confusion flags: {ind['confusion_signals']} · Missed plan tasks: {ind['missed_activities_count']}"
                )
                for r in (ind.get("reasons") or []):
                    st.markdown(f"- **Signal:** {r}")
                for a in (ind.get("recommended_actions") or []):
                    st.markdown(f"- **Suggested Action:** {a}")

    with tab_strat:
        col_s, col_c = st.columns(2)
        with col_s:
            st.subheader("Adaptive Teaching Strategy")
            with st.container(border=True):
                st.markdown(f"**{strategy.get('strategy_title', '')}**")
                if strategy.get("is_overridden"):
                    st.caption("Student override active (manual selection overrides automatic heuristic).")
                else:
                    st.caption("Selected automatically from your learning evidence and check-in.")
                st.write(
                    f"AI Tutor Mode: `{strategy.get('recommended_response_mode_label')}` · "
                    f"Recommended Difficulty: `{strategy.get('recommended_difficulty')}` · "
                    f"Focus Block: `{strategy.get('recommended_session_minutes')} min`"
                )
                for r in (strategy.get("rationale") or []):
                    st.markdown(f"- {r}")
                st.markdown("**Tactics:**")
                for tac in (strategy.get("pedagogical_tactics") or []):
                    st.markdown(f"- {tac}")

                if st.button("Open AI Tutor with Strategy", type="primary", use_container_width=True, key="mentor_to_tutor"):
                    st.session_state["mentor_suggested_mode"] = strategy.get("recommended_response_mode")
                    st.session_state["mentor_suggested_difficulty"] = strategy.get("recommended_difficulty")
                    navigate_to("AI Tutor")
                    st.rerun()

            cur_override = strategy.get("override_key") or "auto"
            strat_keys = [k for k, _ in _STRATEGY_OPTIONS]
            strat_labels = dict(_STRATEGY_OPTIONS)
            sel_strat = st.selectbox(
                "Override Teaching Strategy (Optional)",
                options=strat_keys,
                index=strat_keys.index(cur_override) if cur_override in strat_keys else 0,
                format_func=lambda k: strat_labels.get(k, k),
                key="mentor_strategy_select",
            )
            if st.button("Save Strategy Preference", use_container_width=True, key="save_mentor_strat_btn"):
                s_resp = update_mentor_strategy(token, sel_strat)
                if not handle_api_auth_error(s_resp) and s_resp.get("ok"):
                    st.success("Teaching strategy preference updated.")
                    st.rerun()

        with col_c:
            st.subheader("Optional Learning Check-In")
            st.caption("Completely optional and private. Tell the mentor how your study session feels right now, or clear/skip anytime.")
            if active_checkin:
                with st.container(border=True):
                    st.markdown(
                        f"**Active Check-In:** `{active_checkin['mood_state'].title()}` "
                        + (f"· Energy {active_checkin['energy_level']}/5" if active_checkin.get("energy_level") else "")
                    )
                    if active_checkin.get("notes"):
                        st.caption(active_checkin["notes"])
                    dc1, dc2 = st.columns(2)
                    with dc1:
                        if st.button("Remove Active Check-In", use_container_width=True, key="del_one_checkin"):
                            d_resp = delete_mentor_checkin(token, active_checkin["id"])
                            if not handle_api_auth_error(d_resp) and d_resp.get("ok"):
                                st.rerun()
                    with dc2:
                        if st.button("Clear All Check-Ins", use_container_width=True, key="del_all_checkins"):
                            d_resp = clear_all_mentor_checkins(token)
                            if not handle_api_auth_error(d_resp) and d_resp.get("ok"):
                                st.rerun()

            subj_resp = get_subjects(token)
            subjects = subj_resp.get("data") or [] if subj_resp.get("ok") else []
            subj_opts = [None] + [s["id"] for s in subjects]
            subj_names = {s["id"]: s["name"] for s in subjects}

            sel_subj = st.selectbox(
                "Subject Focus (Optional)",
                options=subj_opts,
                format_func=lambda sid: "General / All Subjects" if sid is None else subj_names.get(sid, f"Subject {sid}"),
                key="checkin_subj_select",
            )
            topic_opts = [None]
            topic_names: dict[int, str] = {}
            if sel_subj is not None:
                t_resp = get_subject_topics(token, sel_subj)
                t_raw = t_resp.get("data") if t_resp.get("ok") else []
                t_list = t_raw.get("topics", []) if isinstance(t_raw, dict) else (t_raw or [])
                topic_opts.extend(t["id"] for t in t_list)
                topic_names = {t["id"]: t["name"] for t in t_list}
            sel_topic = st.selectbox(
                "Topic Focus (Optional)",
                options=topic_opts,
                format_func=lambda tid: "General Topic" if tid is None else topic_names.get(tid, f"Topic {tid}"),
                key="checkin_topic_select",
            )

            with st.form("mentor_checkin_form"):
                mood_keys = [m[0] for m in _MOOD_OPTIONS]
                mood_labels = dict(_MOOD_OPTIONS)
                mood_choice = st.selectbox(
                    "How are you feeling about studying right now?",
                    options=mood_keys,
                    format_func=lambda k: mood_labels.get(k, k),
                )
                need_simple = st.checkbox("I need a simpler explanation")
                need_practice = st.checkbox("I need more targeted practice")
                energy_val = st.slider("Current focus / energy level", min_value=1, max_value=5, value=3)
                notes_val = st.text_input("Optional note for your session (private)")
                if st.form_submit_button("Save Check-In", type="primary", use_container_width=True):
                    c_resp = create_mentor_checkin(
                        token,
                        {
                            "mood_state": mood_choice,
                            "subject_id": sel_subj,
                            "topic_id": sel_topic,
                            "needs_simpler_explanation": need_simple,
                            "needs_more_practice": need_practice,
                            "energy_level": energy_val,
                            "notes": notes_val or None,
                        },
                    )
                    if not handle_api_auth_error(c_resp):
                        if c_resp.get("ok"):
                            st.success("Check-in saved and mentor recommendations adapted.")
                            st.rerun()
                        else:
                            st.error(c_resp.get("error") or "Could not save check-in.")

    with tab_path:
        st.caption(path.get("current_position_label", ""))
        nodes = path.get("nodes") or []
        subj_filter_opts = ["All Subjects"] + sorted({n["subject_name"] for n in nodes})
        sel_p_subj = st.selectbox("Filter Path by Subject", options=subj_filter_opts, key="mentor_path_subj")
        filtered_nodes = nodes if sel_p_subj == "All Subjects" else [n for n in nodes if n["subject_name"] == sel_p_subj]

        for node in filtered_nodes:
            stat = node["node_status"]
            n_pill = "pill-teal" if stat == "Proficient" else ("pill-rose" if stat == "Needs Support" else ("pill-indigo" if stat == "In Progress" else "pill-slate"))
            with st.container(border=True):
                c_left, c_right = st.columns([4, 1.3])
                with c_left:
                    st.markdown(
                        f"**#{node['order_index']} · {node['topic_name']}** "
                        f"<span class='pill {n_pill}'>{stat}</span> "
                        f"<span class='pill pill-slate'>{node['subject_name']}</span>",
                        unsafe_allow_html=True,
                    )
                    prereq_txt = ", ".join(node.get("prerequisite_topic_names") or []) or "None (Foundational)"
                    res_txt = ", ".join(node.get("suggested_resources") or []) or "See Library"
                    st.caption(
                        f"Prerequisites: {prereq_txt} · Practice Difficulty: {node['suggested_practice_difficulty']} · "
                        f"Revision: {node['revision_status']} · Uploaded Notes: {node['uploaded_materials_count']}"
                    )
                    st.caption(f"Resources: {res_txt} · Next: {node['recommended_action']}")
                with c_right:
                    if st.button(f"Open {node['target_page']}", key=f"path_go_{node['topic_id']}", use_container_width=True):
                        navigate_to(node["target_page"])
                        st.rerun()
