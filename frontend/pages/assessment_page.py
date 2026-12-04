"""Diagnostic assessment selection, taking, and confirmed submission page."""

import streamlit as st

from frontend.components.assessment_components import render_question_card
from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    render_page_header,
    require_auth_guard,
)
from frontend.utils.api_client import (
    get_subject_topics,
    get_subjects,
    start_assessment,
    submit_assessment,
)

ASSESSMENT_DIFFICULTIES = ["Beginner", "Intermediate", "Advanced", "Mixed"]


def _render_active_assessment(token: str, session_data: dict) -> None:
    assessment_id = int(session_data["assessment_id"])
    questions = session_data.get("questions") or []
    total = len(questions)

    st.title("Active Diagnostic Assessment")
    st.caption(
        f"Subject: **{session_data.get('subject_name')}** | "
        f"Topic: **{session_data.get('topic_name') or 'All Topics'}** | "
        f"Difficulty: **{session_data.get('difficulty_level')}**"
    )
    if session_data.get("notice"):
        st.info(session_data["notice"])

    answers_map: dict[int, str | None] = st.session_state.setdefault("assessment_answers", {})

    for idx, q in enumerate(questions, start=1):
        choice = render_question_card(idx, total, q, assessment_id, answers_map)
        answers_map[int(q["id"])] = choice

    answered_count = sum(1 for q in questions if answers_map.get(int(q["id"])) is not None)
    unanswered_count = total - answered_count
    st.progress(answered_count / total if total else 0.0)
    st.write(
        f"**Progress:** {answered_count} of {total} answered "
        f"({unanswered_count} unanswered)."
    )

    st.divider()
    confirm_checked = st.checkbox(
        "I confirm I want to submit my final answers for evaluation (submissions cannot be edited afterward).",
        key=f"confirm_submit_{assessment_id}",
    )

    col_sub, col_cancel = st.columns([2, 1])
    with col_sub:
        if st.button(
            "Submit Assessment",
            type="primary",
            use_container_width=True,
            disabled=not confirm_checked,
        ):
            payload_answers = [
                {
                    "question_id": int(q["id"]),
                    "selected_option": answers_map.get(int(q["id"])),
                }
                for q in questions
            ]
            with st.spinner("Evaluating your answers securely on the server..."):
                res = submit_assessment(token, assessment_id, payload_answers)
            if handle_api_auth_error(res):
                return
            if res["ok"]:
                st.session_state["last_assessment_result"] = res["data"]
                st.session_state["selected_result_id"] = assessment_id
                st.session_state["active_assessment"] = None
                st.session_state["assessment_answers"] = {}
                navigate_to("Assessment Results")
                st.rerun()
            else:
                st.error(res["error"] or "Failed to submit assessment.")

    with col_cancel:
        if st.button("Exit Without Submitting", use_container_width=True):
            st.session_state["active_assessment"] = None
            st.session_state["assessment_answers"] = {}
            st.info("Assessment session paused. You can resume it anytime from Assessment History.")
            st.rerun()


def render_assessment_page() -> None:
    """Render assessment configuration or active question-answering screen."""
    if not require_auth_guard("Take Assessment"):
        return

    token = st.session_state["access_token"]
    active = st.session_state.get("active_assessment")
    if active and active.get("status") == "in_progress":
        _render_active_assessment(token, active)
        return

    render_page_header(
        "📝 Take Diagnostic Assessment",
        "Select a subject, topic, and difficulty level to benchmark your current topic mastery.",
    )

    with st.spinner("Loading available subjects..."):
        subj_resp = get_subjects(token)
    if handle_api_auth_error(subj_resp):
        return
    if not subj_resp["ok"]:
        st.error(subj_resp["error"] or "Failed to load subjects.")
        return

    subjects = subj_resp["data"] or []
    if not subjects:
        st.warning("No active subjects are available yet. Run the question bank seed script first.")
        return

    subject_labels = {
        s["id"]: f"{s['name']} ({s['topic_count']} topics, {s['question_count']} questions)"
        for s in subjects
    }
    selected_subject_id = st.selectbox(
        "Select subject",
        options=[s["id"] for s in subjects],
        format_func=lambda sid: subject_labels[sid],
    )
    selected_subject = next(s for s in subjects if s["id"] == selected_subject_id)
    st.caption(f"Demo Curriculum: {selected_subject['description']}")

    with st.spinner("Loading subject topics..."):
        topics_resp = get_subject_topics(token, selected_subject_id)
    if handle_api_auth_error(topics_resp):
        return
    if not topics_resp["ok"]:
        st.error(topics_resp["error"] or "Failed to load topics.")
        return

    topics = (topics_resp["data"] or {}).get("topics") or []
    topic_options: list[int | None] = [None] + [int(t["id"]) for t in topics]
    topic_map = {int(t["id"]): t for t in topics}

    def _format_topic(tid: int | None) -> str:
        if tid is None:
            return "All Topics in Subject"
        t = topic_map[tid]
        qcounts = t.get("question_counts") or {}
        return f"{t['name']} ({t['difficulty_level']} · {qcounts.get('total', 0)} questions)"

    selected_topic_id = st.selectbox(
        "Select topic",
        options=topic_options,
        format_func=_format_topic,
    )

    if selected_topic_id is not None:
        t_info = topic_map[selected_topic_id]
        prereqs = t_info.get("prerequisite_topic_names") or []
        qcounts = t_info.get("question_counts") or {}
        st.info(
            f"**Topic Focus:** {t_info['description']}\n\n"
            f"**Prerequisites:** {', '.join(prereqs) if prereqs else 'None'} | "
            f"**Available Questions:** Beginner ({qcounts.get('Beginner', 0)}), "
            f"Intermediate ({qcounts.get('Intermediate', 0)}), "
            f"Advanced ({qcounts.get('Advanced', 0)})"
        )

    col_diff, col_cnt = st.columns(2)
    with col_diff:
        difficulty_level = st.selectbox(
            "Select assessment difficulty",
            options=ASSESSMENT_DIFFICULTIES,
            index=0,
        )
    with col_cnt:
        question_count = st.slider(
            "Number of questions",
            min_value=1,
            max_value=15,
            value=5,
        )

    if st.button("Start Assessment", type="primary", use_container_width=True):
        with st.spinner("Preparing randomized questions..."):
            start_resp = start_assessment(
                token,
                {
                    "subject_id": selected_subject_id,
                    "topic_id": selected_topic_id,
                    "difficulty_level": difficulty_level,
                    "question_count": int(question_count),
                },
            )
        if handle_api_auth_error(start_resp):
            return
        if start_resp["ok"]:
            st.session_state["active_assessment"] = start_resp["data"]
            st.session_state["assessment_answers"] = {}
            st.rerun()
        else:
            st.error(start_resp["error"] or "Could not start assessment.")
