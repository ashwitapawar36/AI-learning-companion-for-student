"""Student dashboard page combining Phase 0 connectivity, Phase 1 profile, and Phase 2 analytics."""

import streamlit as st

from frontend.components.performance_components import (
    render_score_trend_chart,
    render_strengths_weaknesses_summary,
    render_subject_performance_chart,
    render_topic_mastery_chart,
)
from frontend.components.ui_helpers import (
    PLANNED_FEATURES,
    clear_auth_session,
    is_authenticated,
    navigate_to,
    render_connectivity_panel,
    set_auth_session,
)
from frontend.utils.api_client import (
    get_assessment_history,
    get_current_student,
    get_learning_profile,
    get_performance_overview,
    get_recommendations,
    get_tutor_interactions_summary,
    get_tutor_status,
    list_conversations,
    list_documents,
    list_goals,
    get_due_revisions,
    get_reminders,
    get_resource_recommendations,
    get_study_progress_overview,
    get_today_study_plan,
    logout_student,
)


def _handle_logout() -> None:
    token = st.session_state.get("access_token")
    if token:
        logout_student(token)
    clear_auth_session("You have been logged out securely.")
    navigate_to("Login")
    st.rerun()


def render_dashboard_page() -> None:
    """Render landing dashboard when logged out or personalized learning dashboard when logged in."""
    if is_authenticated():
        token = st.session_state["access_token"]
        me_resp = get_current_student(token)
        if me_resp["reachable"]:
            if me_resp["ok"]:
                set_auth_session(token, me_resp["data"])
            elif me_resp["status_code"] in (401, 403):
                clear_auth_session("Your session expired or was logged out. Please sign in again.")
                navigate_to("Login")
                st.rerun()
                return

        student = st.session_state["current_student"]
        profile = student.get("profile") or {}
        full_name = student.get("full_name", "Student")

        lp_resp = get_learning_profile(token)
        perf_resp = get_performance_overview(token)
        rec_resp = get_recommendations(token)
        hist_resp = get_assessment_history(token)
        docs_resp = list_documents(token)
        tutor_status_resp = get_tutor_status(token)
        interactions_resp = get_tutor_interactions_summary(token)
        conv_resp = list_conversations(token)
        today_plan_resp = get_today_study_plan(token)
        goals_resp = list_goals(token, status_filter="active")
        rev_due_resp = get_due_revisions(token)
        progress_resp = get_study_progress_overview(token)
        rem_resp = get_reminders(token)
        res_rec_resp = get_resource_recommendations(token, refresh=False)

        lp = lp_resp["data"] if lp_resp.get("ok") and isinstance(lp_resp.get("data"), dict) else {}
        perf = perf_resp["data"] if perf_resp.get("ok") and isinstance(perf_resp.get("data"), dict) else {}
        rec_data = rec_resp["data"] if rec_resp.get("ok") and isinstance(rec_resp.get("data"), dict) else {}
        history = hist_resp["data"] if hist_resp.get("ok") and isinstance(hist_resp.get("data"), list) else []
        docs_list = (docs_resp.get("data") or {}).get("documents", []) if docs_resp.get("ok") else []
        tutor_status = tutor_status_resp.get("data") if tutor_status_resp.get("ok") and isinstance(tutor_status_resp.get("data"), dict) else {}
        interactions = interactions_resp.get("data") if interactions_resp.get("ok") and isinstance(interactions_resp.get("data"), dict) else {}
        conversations = (conv_resp.get("data") or {}).get("conversations", []) if conv_resp.get("ok") else []
        today_plan = today_plan_resp.get("data") if today_plan_resp.get("ok") and isinstance(today_plan_resp.get("data"), dict) else {}
        active_goals_list = (goals_resp.get("data") or {}).get("goals", []) if goals_resp.get("ok") else []
        rev_due_data = rev_due_resp.get("data") if rev_due_resp.get("ok") and isinstance(rev_due_resp.get("data"), dict) else {}
        progress_data = progress_resp.get("data") if progress_resp.get("ok") and isinstance(progress_resp.get("data"), dict) else {}
        rem_data = rem_resp.get("data") if rem_resp.get("ok") and isinstance(rem_resp.get("data"), dict) else {}
        res_recs = (res_rec_resp.get("data") or {}).get("recommendations", []) if res_rec_resp.get("ok") else []

        st.markdown(
            f"""
            <div class="hero-card">
                <div class="hero-title">Welcome back, {full_name}!</div>
                <p class="hero-subtitle">
                    Your AI Learning Companion dashboard summarizes your learning profile, measured assessment progress,
                    strengths and gaps, and personalized study next steps.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        b1, b2, b3, b4, b5, b6 = st.columns(6)
        with b1:
            if st.button("Ask AI Tutor", type="primary", use_container_width=True):
                navigate_to("AI Tutor")
                st.rerun()
        with b2:
            if st.button("Study Materials", use_container_width=True):
                navigate_to("My Study Materials")
                st.rerun()
        with b3:
            if st.button("Take Assessment", use_container_width=True):
                navigate_to("Take Assessment")
                st.rerun()
        with b4:
            if st.button("Learning Profile", use_container_width=True):
                navigate_to("Learning Profile")
                st.rerun()
        with b5:
            if st.button("My Profile", use_container_width=True):
                navigate_to("Profile Management")
                st.rerun()
        with b6:
            if st.button("Logout", use_container_width=True):
                _handle_logout()

        # Key KPI metrics
        completion_pct = lp.get("profile_completion_percentage", 0)
        completed_count = perf.get("total_assessments_completed", 0)
        avg_score = perf.get("overall_average_score")
        latest_score = perf.get("latest_assessment_score")
        derived_level = perf.get("assessment_derived_knowledge_level")
        self_level = lp.get(
            "self_assessed_knowledge_level",
            profile.get("self_assessed_knowledge_level", "Beginner"),
        )
        daily_goal = lp.get("daily_study_goal", profile.get("daily_study_goal", 60))

        k1, k2, k3, k4, k5 = st.columns(5)
        k1.metric("Profile Completion", f"{completion_pct}%")
        k2.metric("Knowledge Level", derived_level or f"{self_level} (Self)")
        k3.metric("Assessments Completed", completed_count)
        k4.metric("Average Score", f"{avg_score:.1f}%" if avg_score is not None else "No data")
        k5.metric("Latest Score", f"{latest_score:.1f}%" if latest_score is not None else "No data")

        # Profile Summary, Academic Information, Learning Preferences
        col_summary, col_acad, col_prefs = st.columns(3)
        with col_summary:
            st.markdown("#### Profile Summary")
            st.write(f"**Daily Study Goal:** {daily_goal} min/day")
            st.write("**Bio:**", profile.get("bio") or "No bio added yet.")
            interests = profile.get("areas_of_interest") or []
            st.write("**Interests:**", ", ".join(interests) if interests else "Not set yet")
            st.write("**Self-Assessed Level:**", self_level)

        with col_acad:
            st.markdown("#### Academic Information")
            st.write("**Email:**", student.get("email", "-"))
            st.write("**Academic Level:**", student.get("academic_level", "-"))
            st.write("**Course / Stream:**", student.get("course_or_stream") or "Not specified")
            studied = lp.get("subjects_studied") or profile.get("subjects_studied") or []
            st.write("**Subjects Studied:**", ", ".join(studied) if studied else "Not set yet")

        with col_prefs:
            st.markdown("#### Learning Preferences")
            st.write("**Learning Style:**", profile.get("preferred_learning_style", "Step-by-Step"))
            st.write(
                "**Explanation Difficulty:**",
                str(profile.get("preferred_explanation_difficulty", "intermediate")).title(),
            )
            st.write(
                "**Learning Pace:**",
                str(lp.get("preferred_learning_pace", profile.get("preferred_learning_pace", "moderate"))).title(),
            )
            st.write(
                "**Language:**",
                lp.get("preferred_learning_language", profile.get("preferred_learning_language", "English")),
            )

        st.divider()
        st.subheader("Today's Study Plan, Goals, Revisions & In-App Reminders")
        p1, p2, p3, p4 = st.columns(4)
        p1.metric(
            "Today's Study Time",
            f"{progress_data.get('completed_study_minutes_today', 0)} / {progress_data.get('daily_goal_minutes', daily_goal)} min",
        )
        p2.metric(
            "Weekly Study Target",
            f"{progress_data.get('completed_study_minutes_week', 0)} / {progress_data.get('weekly_target_minutes', 420)} min",
        )
        p3.metric("Active Academic Goals", len(active_goals_list))
        due_revs_cnt = len(rev_due_data.get("due_today") or []) + len(rev_due_data.get("overdue") or [])
        p4.metric("Topics Due for Revision", due_revs_cnt)

        dp1, dp2 = st.columns(2)
        with dp1:
            st.markdown("#### Today's Scheduled Study Activities")
            t_acts = today_plan.get("activities") or []
            if t_acts:
                for act in t_acts[:4]:
                    st.write(f"- **[{act['status'].upper()}]** {act['title']} ({act['estimated_minutes']}m)")
            else:
                st.caption("No study activities scheduled for today yet. Generate a plan in **My Study Planner**.")
            if st.button("Open My Study Planner →", key="dash_open_planner"):
                navigate_to("My Study Planner")
                st.rerun()

            st.markdown("#### Recommended Learning Resources")
            if res_recs:
                for r in res_recs[:2]:
                    st.write(f"- **{r['title']}** ({r.get('difficulty_level', '')})")
            else:
                st.caption("Visit **Learning Resources** to explore curated docs and RAG passages.")
        with dp2:
            st.markdown("#### Active In-App Study Reminders")
            rems = rem_data.get("reminders") or []
            if rems:
                for rm in rems[:4]:
                    tag = "🔴 Overdue" if rm.get("is_overdue") else "🔔 Upcoming"
                    st.write(f"- {tag}: **{rm['title']}**")
                st.caption("Reminders are in-app only when active.")
            else:
                st.caption("No active reminders right now.")

            st.markdown("#### Active Goals Snapshot")
            if active_goals_list:
                for g in active_goals_list[:3]:
                    st.write(f"- **{g['title']}** — {g.get('progress_percentage', 0.0):.1f}%")
            else:
                st.caption("Set goals in **Academic Goals** to track milestones.")

        st.divider()
        st.subheader("Study Materials & AI Tutor Overview")
        t1, t2, t3, t4 = st.columns(4)
        indexed_count = sum(1 for d in docs_list if d.get("status") == "Indexed")
        total_chunks = tutor_status.get("indexed_chunks_count", 0)
        ollama_ready = bool(tutor_status.get("ollama_available") and tutor_status.get("model_available"))
        t1.metric("Study Documents", f"{indexed_count} / {len(docs_list)} Indexed")
        t2.metric("Vector Chunks Ready", total_chunks)
        t3.metric("AI Tutor Interactions", interactions.get("total_interactions", 0))
        t4.metric(
            "Local Ollama Tutor",
            "Online" if ollama_ready else "Offline",
            delta=tutor_status.get("model_configured", "qwen2.5:3b"),
        )

        tut_col1, tut_col2 = st.columns(2)
        with tut_col1:
            recent_topics = interactions.get("recent_topics") or []
            st.markdown("#### Recent Tutor Study Topics")
            if recent_topics:
                for topic_lbl in recent_topics[:4]:
                    st.write(f"- {topic_lbl}")
            else:
                st.caption("No AI Tutor questions asked yet. Upload notes and start asking doubts!")
        with tut_col2:
            st.markdown("#### Recent Tutor Conversations")
            if conversations:
                for conv in conversations[:3]:
                    st.write(f"- **#{conv['id']}** {conv['title']} ({conv.get('message_count', 0)} msgs)")
            else:
                st.caption("No saved conversations yet.")

        st.divider()
        st.subheader("Learning Performance & Knowledge Insights")
        if perf.get("has_assessments"):
            ch1, ch2 = st.columns(2)
            with ch1:
                render_score_trend_chart(perf.get("score_trend") or [])
            with ch2:
                render_subject_performance_chart(perf.get("subject_performance") or [])
            render_topic_mastery_chart(perf.get("topic_performance") or [])
            render_strengths_weaknesses_summary(perf)
        else:
            st.info(
                "No diagnostic assessments completed yet. Start an assessment to measure your actual subject and topic mastery—your dashboard will update automatically with real statistics."
            )

        st.divider()
        col_rec, col_hist = st.columns(2)
        with col_rec:
            st.subheader("Suggested Next Activity & Recommendations")
            if rec_data.get("next_suggested_activity"):
                st.success(f"**Next Suggested Activity:** {rec_data['next_suggested_activity']}")
            recs = rec_data.get("recommendations") or []
            if recs:
                for rec in recs[:3]:
                    with st.container(border=True):
                        st.markdown(f"**{rec.get('title', '')}** (`{rec.get('priority_level', 'medium')}`)")
                        st.caption(rec.get("description", ""))
                if st.button("View All Recommendations", use_container_width=True):
                    navigate_to("Personalized Recommendations")
                    st.rerun()
            else:
                st.caption("Complete your learning profile or take a diagnostic assessment to generate tailored recommendations.")

        with col_hist:
            st.subheader("Recent Assessment History")
            if history:
                for item in history[:4]:
                    score_txt = (
                        f"{item['percentage']:.1f}% ({item.get('derived_knowledge_level')})"
                        if item.get("status") == "completed" and item.get("percentage") is not None
                        else "In Progress"
                    )
                    with st.container(border=True):
                        st.markdown(
                            f"**#{item['assessment_id']} · {item.get('subject_name')}** "
                            f"({item.get('topic_name') or 'All Topics'})"
                        )
                        st.caption(f"Difficulty: {item.get('difficulty_level')} · Result: {score_txt}")
                if st.button("Open Full Assessment History", use_container_width=True):
                    navigate_to("Assessment History")
                    st.rerun()
            else:
                st.caption("No assessment history yet. Start your first diagnostic quiz from Take Assessment.")

    else:
        st.markdown(
            """
            <div class="hero-card">
                <div class="hero-title">AI Learning Companion for Students</div>
                <p class="hero-subtitle">
                    Welcome! Sign in or create a student account to personalize your learning profile, take diagnostic
                    assessments across 5 core subjects, analyze your strengths and gaps, and receive tailored recommendations.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        cta_col1, cta_col2, _ = st.columns([1.1, 1.2, 3.7])
        with cta_col1:
            if st.button("Login", type="primary", use_container_width=True):
                navigate_to("Login")
                st.rerun()
        with cta_col2:
            if st.button("Register", use_container_width=True):
                navigate_to("Register")
                st.rerun()

    st.divider()
    render_connectivity_panel()

    st.divider()
    st.subheader("Planned Features Roadmap")
    st.caption("Phases 0–4 are active (Accounts, Assessments, Study Materials RAG, AI Tutor, Study Planner, Resources & Practice). Upcoming module is listed below.")

    left_col, right_col = st.columns(2)
    for idx, (title, phase_label, description) in enumerate(PLANNED_FEATURES):
        target_col = left_col if idx % 2 == 0 else right_col
        with target_col:
            st.markdown(
                f"""
                <div class="feature-card">
                    <div class="feature-title">{title} <span class="badge-planned">{phase_label} · Coming Soon</span></div>
                    <p class="feature-desc">{description}</p>
                </div>
                """,
                unsafe_allow_html=True,
            )
