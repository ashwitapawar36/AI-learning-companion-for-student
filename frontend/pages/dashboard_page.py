"""Landing page and redesigned personalized Student Dashboard."""

import streamlit as st

from frontend.components.performance_components import (
    render_score_trend_chart,
    render_strengths_weaknesses_summary,
    render_subject_performance_chart,
    render_topic_mastery_chart,
)
from frontend.components.ui_helpers import (
    clear_auth_session,
    is_authenticated,
    navigate_to,
    render_connectivity_panel,
    set_auth_session,
)
from frontend.utils.api_client import (
    get_assessment_history,
    get_current_student,
    get_due_revisions,
    get_learning_profile,
    get_mentor_overview,
    get_performance_overview,
    get_recommendations,
    get_reminders,
    get_resource_recommendations,
    get_study_progress_overview,
    get_tutor_interactions_summary,
    get_tutor_status,
    get_today_study_plan,
    list_conversations,
    list_documents,
    list_goals,
)

_LANDING_HIGHLIGHTS = [
    (
        "🤖 Personalized AI Tutoring",
        "Ask academic questions across 8 pedagogical modes tailored to your level, pace, and preferred learning style.",
    ),
    (
        "📚 Study Material Q&A (RAG)",
        "Upload private PDF, DOCX, and TXT notes indexed locally with FAISS for source-cited answers.",
    ),
    (
        "📅 Intelligent Study Planning",
        "Turn goals and weekly availability into conflict-free daily schedules with non-destructive rescheduling.",
    ),
    (
        "⚡ Adaptive Assessments & Practice",
        "Benchmark topic mastery with diagnostic quizzes, practice with instant explanations, and retry missed items.",
    ),
    (
        "📈 Learning Progress Tracking",
        "Track study timer sessions, spaced-repetition reviews, goals, and subject-level trends clearly.",
    ),
    (
        "🧭 Intelligent AI Mentor",
        "Spot early difficulty signals, adapt teaching strategies, share optional check-ins, and follow a guided path.",
    ),
]


def render_dashboard_page() -> None:
    """Render clean student-facing landing page when logged out or unified SaaS dashboard when signed in."""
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
        mentor_resp = get_mentor_overview(token)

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
        mentor_ov = mentor_resp.get("data") if mentor_resp.get("ok") and isinstance(mentor_resp.get("data"), dict) else {}

        mentor_strat = (mentor_ov.get("teaching_strategy") or {}).get("strategy_title", "Guided Support")
        mentor_stat = mentor_ov.get("overall_status_label", "Personalized Workspace Active")

        st.markdown(
            f"""
            <div class="hero-card">
                <div class="hero-title">Welcome back, {full_name}!</div>
                <p class="hero-subtitle">
                    <span class="pill pill-indigo">{mentor_stat}</span>
                    <span class="pill pill-teal">Strategy: {mentor_strat}</span>
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        # Clean 2-Row Quick Action Grid (avoids narrow wrapped buttons)
        st.markdown("##### Quick Actions")
        qa1, qa2, qa3, qa4 = st.columns(4)
        with qa1:
            if st.button("🤖 Ask AI Tutor", type="primary", use_container_width=True, key="qa_tutor"):
                navigate_to("AI Tutor")
                st.rerun()
        with qa2:
            if st.button("🧭 Open AI Mentor", use_container_width=True, key="qa_mentor"):
                navigate_to("AI Mentor")
                st.rerun()
        with qa3:
            if st.button("📚 Upload Material", use_container_width=True, key="qa_upload"):
                navigate_to("My Study Materials")
                st.rerun()
        with qa4:
            if st.button("📝 Take Assessment", use_container_width=True, key="qa_assess"):
                navigate_to("Take Assessment")
                st.rerun()

        qa5, qa6, qa7, qa8 = st.columns(4)
        with qa5:
            if st.button("⚡ Start Practice", use_container_width=True, key="qa_practice"):
                navigate_to("Adaptive Practice")
                st.rerun()
        with qa6:
            if st.button("📅 Study Plan", use_container_width=True, key="qa_plan"):
                navigate_to("My Study Planner")
                st.rerun()
        with qa7:
            if st.button("⏱️ Study Timer", use_container_width=True, key="qa_timer"):
                navigate_to("Study Timer")
                st.rerun()
        with qa8:
            if st.button("📊 My Performance", use_container_width=True, key="qa_perf"):
                navigate_to("My Performance")
                st.rerun()

        # Core Metric Row
        daily_goal = lp.get("daily_study_goal", profile.get("daily_study_goal", 60))
        completed_count = perf.get("total_assessments_completed", 0)
        avg_score = perf.get("overall_average_score")
        due_revs_cnt = len(rev_due_data.get("due_today") or []) + len(rev_due_data.get("overdue") or [])

        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric(
            "Daily Study",
            f"{progress_data.get('completed_study_minutes_today', 0)} / {progress_data.get('daily_goal_minutes', daily_goal)}m",
        )
        m2.metric(
            "Weekly Study",
            f"{progress_data.get('completed_study_minutes_week', 0)} / {progress_data.get('weekly_target_minutes', 420)}m",
        )
        m3.metric("Active Goals", len(active_goals_list))
        m4.metric(
            "Assessments",
            f"{completed_count}" + (f" ({avg_score:.1f}%)" if avg_score is not None else ""),
        )
        m5.metric("Due Revisions", due_revs_cnt)

        # AI Mentor Recommendations + Recent Activity
        st.divider()
        mcol1, mcol2 = st.columns([1.35, 1])
        with mcol1:
            st.subheader("AI Mentor Recommendations")
            m_recs = mentor_ov.get("top_recommendations") or []
            if m_recs:
                for mr in m_recs[:3]:
                    with st.container(border=True):
                        st.markdown(
                            f"<span class='pill pill-indigo'>{mr.get('priority', 'medium').upper()}</span> "
                            f"**{mr.get('title', '')}**",
                            unsafe_allow_html=True,
                        )
                        st.caption(mr.get("reason", ""))
                        if st.button(f"Go to {mr['target_page']}", key=f"dash_mrec_{mr['id']}"):
                            navigate_to(mr["target_page"])
                            st.rerun()
            else:
                st.info("Open AI Mentor to configure an optional check-in or inspect your prerequisite learning path.")
                if st.button("Visit AI Mentor Workspace", key="dash_visit_mentor_empty"):
                    navigate_to("AI Mentor")
                    st.rerun()

        with mcol2:
            st.subheader("Recent Learning Activity")
            recent_ev = ((mentor_ov.get("analytics") or {}).get("recent_learning_events")) or []
            if recent_ev:
                for ev in recent_ev[:5]:
                    st.write(f"- **{ev.get('type')}:** {ev.get('title')} ({ev.get('detail')})")
            else:
                st.caption("No study activity recorded yet. Try taking a diagnostic quiz or starting the study timer.")

            attn_topics = mentor_ov.get("topics_needing_attention") or []
            if attn_topics:
                st.markdown("#### Topics Needing Attention")
                for ind in attn_topics[:3]:
                    st.write(f"- **{ind['topic_name']}** · `{ind['indicator_level']}`")

        # Today's Plan, Revisions, Goals, Reminders
        st.divider()
        st.subheader("Today's Schedule, Goals & Reminders")
        dp1, dp2 = st.columns(2)
        with dp1:
            st.markdown("#### Today's Study Plan")
            t_acts = today_plan.get("activities") or []
            if t_acts:
                for act in t_acts[:4]:
                    st.write(f"- **[{act['status'].upper()}]** {act['title']} ({act['estimated_minutes']}m)")
            else:
                st.caption("No activities scheduled for today yet. Generate a weekly or daily schedule in My Study Planner.")

            st.markdown("#### Upcoming Revisions")
            revs_combined = (rev_due_data.get("overdue") or []) + (rev_due_data.get("due_today") or [])
            if revs_combined:
                for rv in revs_combined[:3]:
                    tag = "Overdue" if rv.get("is_overdue") else "Due Today"
                    st.write(f"- **{rv.get('topic_name', 'Topic')}** ({tag})")
            else:
                st.caption("No revisions due today.")

        with dp2:
            st.markdown("#### In-App Reminders")
            rems = rem_data.get("reminders") or []
            if rems:
                for rm in rems[:4]:
                    tag = "Overdue" if rm.get("is_overdue") else "Upcoming"
                    st.write(f"- **[{tag}]** {rm['title']}")
                st.caption("Reminders appear in-app while active.")
            else:
                st.caption("No active reminders right now.")

            st.markdown("#### Active Academic Goals")
            if active_goals_list:
                for g in active_goals_list[:3]:
                    st.write(f"- **{g['title']}** — {g.get('progress_percentage', 0.0):.1f}%")
            else:
                st.caption("Set measurable targets inside Academic Goals.")

            if res_recs:
                st.markdown("#### Recommended Resource")
                st.write(f"- **{res_recs[0]['title']}** ({res_recs[0].get('difficulty_level', '')})")

        # Study Materials & AI Tutor Overview (exact subheader preserved for compatibility)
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

        # Performance Analytics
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
                "No diagnostic assessments completed yet. Take a diagnostic assessment to benchmark your subject and topic accuracy."
            )

        st.divider()
        col_rec, col_hist = st.columns(2)
        with col_rec:
            st.subheader("Next Step & Recommendations")
            if rec_data.get("next_suggested_activity"):
                st.success(f"**Next Suggested Activity:** {rec_data['next_suggested_activity']}")
            recs = rec_data.get("recommendations") or []
            if recs:
                for rec in recs[:3]:
                    with st.container(border=True):
                        st.markdown(f"**{rec.get('title', '')}** (`{rec.get('priority_level', 'medium')}`)")
                        st.caption(rec.get("description", ""))
                if st.button("View All Recommendations", use_container_width=True, key="dash_view_all_recs"):
                    navigate_to("Personalized Recommendations")
                    st.rerun()
            else:
                st.caption("Complete your learning profile or take a diagnostic quiz to generate tailored topic recommendations.")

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
                if st.button("Open Full Assessment History", use_container_width=True, key="dash_open_hist"):
                    navigate_to("Assessment History")
                    st.rerun()
            else:
                st.caption("No assessment history yet. Start your first diagnostic quiz from Take Assessment.")

    else:
        # Clean student-facing Educational SaaS Landing Page
        st.markdown(
            """
            <div class="hero-card">
                <div class="hero-title">AI Learning Companion</div>
                <p class="hero-subtitle">
                    Your private, local-first AI study partner: get personalized concept explanations, ask questions grounded in
                    your own study materials, build realistic weekly study plans, practice adaptively, and track mastery with an Intelligent AI Mentor.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        cta_col1, cta_col2, _ = st.columns([1.2, 1.3, 3.5])
        with cta_col1:
            if st.button("Login", type="primary", use_container_width=True, key="landing_login_btn"):
                navigate_to("Login")
                st.rerun()
        with cta_col2:
            if st.button("Register", use_container_width=True, key="landing_register_btn"):
                navigate_to("Register")
                st.rerun()

        st.divider()
        st.subheader("Platform Capabilities")
        left_col, right_col = st.columns(2)
        for idx, (title, description) in enumerate(_LANDING_HIGHLIGHTS):
            target_col = left_col if idx % 2 == 0 else right_col
            with target_col:
                st.markdown(
                    f"""
                    <div class="feature-card">
                        <div class="feature-title">{title}</div>
                        <p class="feature-desc">{description}</p>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

        st.divider()
        render_connectivity_panel()
