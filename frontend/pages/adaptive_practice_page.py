"""Streamlit Adaptive Practice page with RAG Question Generation, Practice Mode, and History."""

import streamlit as st

from frontend.components.practice_components import (
    render_practice_reviews,
    render_validation_badge,
)
from frontend.components.ui_helpers import handle_api_auth_error, require_auth_guard
from frontend.utils.api_client import (
    generate_practice_questions,
    get_practice_history,
    get_subject_topics,
    get_subjects,
    start_practice_session,
    submit_practice_session,
)


def render_adaptive_practice_page() -> None:
    """Render Adaptive Practice workspace clearly distinct from formal diagnostic assessments."""
    if not require_auth_guard("Adaptive Practice"):
        return

    token = st.session_state["access_token"]
    st.title("🧩 Adaptive Practice")
    st.write(
        "Practice dynamically using the validated question bank plus RAG-grounded candidate questions from your study notes. "
        "Practice sessions help build fluency and adapt difficulty without overwriting formal diagnostic scores."
    )

    subj_resp = get_subjects(token)
    if handle_api_auth_error(subj_resp):
        return
    if not subj_resp.get("reachable"):
        st.error(subj_resp.get("error") or "Backend server unreachable.")
        return

    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []
    subj_map = {s["name"]: s["id"] for s in subjects}

    with st.expander("Optional: Generate Practice Questions from Your Study Materials (RAG + Ollama)", expanded=False):
        if subj_map:
            g_subj = st.selectbox("Subject", options=list(subj_map.keys()), key="prac_gen_subj")
            g_tops = get_subject_topics(token, subj_map[g_subj])
            g_top_map = {}
            if g_tops.get("ok") and isinstance(g_tops.get("data"), dict):
                for t in g_tops["data"].get("topics") or []:
                    g_top_map[t["name"]] = t["id"]
            if g_top_map:
                g_top = st.selectbox("Topic", options=list(g_top_map.keys()), key="prac_gen_top")
                c1, c2, c3 = st.columns(3)
                with c1:
                    g_type = st.selectbox("Format", options=["mcq", "true_false"], key="prac_gen_type")
                with c2:
                    g_diff = st.selectbox("Difficulty", options=["Beginner", "Intermediate", "Advanced"], index=1, key="prac_gen_diff")
                with c3:
                    g_cnt = st.number_input("Questions to Generate", min_value=1, max_value=5, value=2, key="prac_gen_cnt")
                if st.button("Generate RAG Practice Questions", key="prac_gen_btn"):
                    with st.spinner("Generating validated study-material practice items locally..."):
                        gres = generate_practice_questions(
                            token,
                            {
                                "subject_id": subj_map[g_subj],
                                "topic_id": g_top_map[g_top],
                                "question_type": g_type,
                                "difficulty_level": g_diff,
                                "count": int(g_cnt),
                            },
                        )
                    if not handle_api_auth_error(gres):
                        if gres.get("ok"):
                            gd = gres["data"]
                            if gd.get("used_bank_fallback"):
                                st.warning(gd.get("fallback_reason") or "Fell back to validated question bank.")
                            else:
                                st.success(f"Generated {len(gd.get('generated_questions', []))} source-supported practice question(s).")

    active_sess = st.session_state.get("active_practice_session")
    last_res = st.session_state.get("last_practice_result")

    if active_sess is None:
        with st.container(border=True):
            st.subheader("Start Adaptive Practice Session")
            if subj_map:
                c1, c2 = st.columns(2)
                with c1:
                    p_subj = st.selectbox("Practice Subject", options=list(subj_map.keys()), key="prac_start_subj")
                    p_tops_r = get_subject_topics(token, subj_map[p_subj])
                    p_top_opts: dict[str, int | None] = {"Recommended / All Topics": None}
                    if p_tops_r.get("ok") and isinstance(p_tops_r.get("data"), dict):
                        for t in p_tops_r["data"].get("topics") or []:
                            p_top_opts[t["name"]] = t["id"]
                    p_top = st.selectbox("Topic", options=list(p_top_opts.keys()), key="prac_start_top")
                with c2:
                    p_diff = st.selectbox(
                        "Difficulty",
                        options=["Auto (Adaptive)", "Beginner", "Intermediate", "Advanced"],
                        key="prac_start_diff",
                    )
                    p_cnt = st.slider("Question Count", min_value=1, max_value=15, value=5, key="prac_start_cnt")
                    p_inc_gen = st.checkbox("Include RAG-generated candidate questions when available", value=True, key="prac_inc_gen")

                if st.button("Start Practice Session", type="primary", key="prac_start_btn"):
                    sres = start_practice_session(
                        token,
                        {
                            "subject_id": subj_map[p_subj],
                            "topic_id": p_top_opts[p_top],
                            "difficulty_level": None if p_diff.startswith("Auto") else p_diff,
                            "question_count": int(p_cnt),
                            "include_generated": p_inc_gen,
                        },
                    )
                    if not handle_api_auth_error(sres):
                        if sres.get("ok"):
                            st.session_state["active_practice_session"] = sres["data"]
                            st.session_state["practice_answers"] = {}
                            st.session_state["last_practice_result"] = None
                            st.rerun()
                        else:
                            st.error(sres.get("error") or "Could not start practice session.")
    else:
        st.subheader(f"Active Practice — {active_sess.get('subject_name')} ({active_sess['difficulty_level']})")
        if active_sess.get("recommended_difficulty_note"):
            st.info(active_sess["recommended_difficulty_note"])

        answers_map = st.session_state.get("practice_answers") or {}
        for q in active_sess.get("questions") or []:
            slot = q["slot_index"]
            with st.container(border=True):
                st.markdown(f"**Q{slot + 1} ({q['topic_name']})** — {q['question_text']}")
                st.caption(render_validation_badge(q.get("validation_status", "")))
                if q.get("hint"):
                    with st.expander("Show Hint", expanded=False):
                        st.write(q["hint"])
                opts = q.get("options") or {}
                if opts:
                    opt_keys = list(opts.keys())
                    sel = st.radio(
                        "Select Answer",
                        options=opt_keys,
                        index=None,
                        format_func=lambda k, o=opts: f"{k}. {o[k]}",
                        key=f"prac_q_{active_sess['session_id']}_{slot}",
                    )
                    if sel is not None:
                        answers_map[str(slot)] = sel
                else:
                    txt = st.text_input("Your Answer", key=f"prac_q_{active_sess['session_id']}_{slot}")
                    if txt.strip():
                        answers_map[str(slot)] = txt.strip()
        st.session_state["practice_answers"] = answers_map

        c1, c2 = st.columns([2, 1])
        with c1:
            if st.button("Submit Practice Answers", type="primary", key="prac_submit_btn"):
                formatted = [
                    {"slot_index": q["slot_index"], "student_answer": answers_map.get(str(q["slot_index"]))}
                    for q in (active_sess.get("questions") or [])
                ]
                sub_r = submit_practice_session(token, active_sess["session_id"], formatted)
                if not handle_api_auth_error(sub_r):
                    if sub_r.get("ok"):
                        st.session_state["last_practice_result"] = sub_r["data"]
                        st.session_state["active_practice_session"] = None
                        st.rerun()
                    else:
                        st.error(sub_r.get("error") or "Practice submission failed.")
        with c2:
            if st.button("Cancel Session View", key="prac_cancel_btn"):
                st.session_state["active_practice_session"] = None
                st.rerun()

    if last_res is not None:
        st.divider()
        st.subheader(
            f"Practice Result — {last_res['score_percentage']:.1f}% ({last_res['correct_count']}/{last_res['total_questions']} correct)"
        )
        if last_res.get("adaptation_reason"):
            st.info(
                f"Recommended Next Difficulty: **{last_res.get('recommended_next_difficulty')}** — "
                f"{last_res['adaptation_reason']}"
            )
        has_wrong = any(r.get("is_correct") is False for r in (last_res.get("question_reviews") or []))
        if has_wrong:
            if st.button("Retry Incorrect Questions Only", key=f"prac_retry_{last_res['session_id']}"):
                r_resp = start_practice_session(
                    token,
                    {
                        "subject_id": last_res["subject_id"],
                        "topic_id": last_res.get("topic_id"),
                        "retry_session_id": last_res["session_id"],
                    },
                )
                if not handle_api_auth_error(r_resp) and r_resp.get("ok"):
                    st.session_state["active_practice_session"] = r_resp["data"]
                    st.session_state["last_practice_result"] = None
                    st.rerun()
        render_practice_reviews(last_res.get("question_reviews") or [])

    st.divider()
    hist_resp = get_practice_history(token)
    if not handle_api_auth_error(hist_resp) and hist_resp.get("ok"):
        sessions = (hist_resp.get("data") or {}).get("sessions") or []
        st.subheader(f"Practice History ({len(sessions)})")
        if not sessions:
            st.caption("No completed practice sessions yet.")
        for s in sessions[:6]:
            score_txt = f"{s['score_percentage']:.1f}%" if s.get("score_percentage") is not None else "In Progress"
            st.write(
                f"- Session #{s['session_id']} · **{s.get('subject_name')}** "
                f"({s.get('topic_name') or 'All Topics'}) · `{s['difficulty_level']}` · {score_txt}"
            )
