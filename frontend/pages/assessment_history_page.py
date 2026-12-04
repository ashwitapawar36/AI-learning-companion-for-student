"""Student assessment history page with resume and result drill-down."""

import streamlit as st

from frontend.components.ui_helpers import (
    handle_api_auth_error,
    navigate_to,
    require_auth_guard,
)
from frontend.utils.api_client import (
    get_assessment,
    get_assessment_history,
    get_assessment_results,
)


def render_assessment_history_page() -> None:
    """Display the authenticated student's past and in-progress assessments."""
    if not require_auth_guard("Assessment History"):
        return

    token = st.session_state["access_token"]
    st.title("Assessment History")
    st.caption("Review your completed diagnostic assessments or resume an in-progress session.")

    with st.spinner("Loading assessment history..."):
        resp = get_assessment_history(token)
    if handle_api_auth_error(resp):
        return
    if not resp["ok"]:
        st.error(resp["error"] or "Could not load assessment history.")
        return

    items = resp["data"] or []
    if not items:
        st.info("You have not started any diagnostic assessments yet.")
        if st.button("Take Your First Assessment", type="primary"):
            navigate_to("Take Assessment")
            st.rerun()
        return

    for item in items:
        aid = int(item["assessment_id"])
        status_label = item.get("status", "in_progress")
        with st.container(border=True):
            c1, c2, c3, c4 = st.columns([3, 1.5, 1.5, 1.5])
            with c1:
                st.markdown(
                    f"**Assessment #{aid} — {item.get('subject_name')}** "
                    f"({item.get('topic_name') or 'All Topics'})"
                )
                st.caption(
                    f"Difficulty: {item.get('difficulty_level')} · "
                    f"Questions: {item.get('total_questions')} · Status: `{status_label}`"
                )
            with c2:
                if status_label == "completed" and item.get("percentage") is not None:
                    st.metric("Score", f"{item['percentage']:.1f}%")
                else:
                    st.write("**Score:** Pending")
            with c3:
                if status_label == "completed":
                    st.metric("Level", item.get("derived_knowledge_level") or "-")
                else:
                    st.write("**Status:** In Progress")
            with c4:
                if status_label == "completed":
                    if st.button("View Results", key=f"hist_res_{aid}", use_container_width=True):
                        with st.spinner("Loading results..."):
                            res_resp = get_assessment_results(token, aid)
                        if handle_api_auth_error(res_resp):
                            return
                        if res_resp["ok"]:
                            st.session_state["selected_result_id"] = aid
                            st.session_state["last_assessment_result"] = res_resp["data"]
                            navigate_to("Assessment Results")
                            st.rerun()
                        else:
                            st.error(res_resp["error"] or "Could not load results.")
                else:
                    if st.button("Resume", key=f"hist_resume_{aid}", type="primary", use_container_width=True):
                        with st.spinner("Loading assessment session..."):
                            sess_resp = get_assessment(token, aid)
                        if handle_api_auth_error(sess_resp):
                            return
                        if sess_resp["ok"]:
                            st.session_state["active_assessment"] = sess_resp["data"]
                            st.session_state["assessment_answers"] = {}
                            navigate_to("Take Assessment")
                            st.rerun()
                        else:
                            st.error(sess_resp["error"] or "Could not resume session.")
