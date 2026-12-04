"""Streamlit Learning Resources Library, RAG Recommendations, Bookmarks, and Completion Page."""

import streamlit as st

from frontend.components.resource_components import render_resource_badges
from frontend.components.ui_helpers import handle_api_auth_error, require_auth_guard
from frontend.utils.api_client import (
    complete_resource,
    create_custom_resource,
    get_resource_recommendations,
    get_subject_topics,
    get_subjects,
    list_resources,
    list_saved_resources,
    save_resource,
    unsave_resource,
)


def render_learning_resources_page() -> None:
    """Render Learning Resources browser and personalized RAG recommendations."""
    if not require_auth_guard("Learning Resources"):
        return

    token = st.session_state["access_token"]
    st.title("📖 Personalized Learning Resources")
    st.write(
        "Explore verified official documentation, your private uploaded study materials, "
        "and personalized recommendations matched to your priorities and knowledge gaps."
    )

    subj_resp = get_subjects(token)
    if handle_api_auth_error(subj_resp):
        return
    if not subj_resp.get("reachable"):
        st.error(subj_resp.get("error") or "Backend server unreachable.")
        return

    subjects = subj_resp.get("data") if subj_resp.get("ok") and isinstance(subj_resp.get("data"), list) else []
    subj_map = {s["name"]: s["id"] for s in subjects}

    tab_rec, tab_browse, tab_saved, tab_add = st.tabs(
        ["Recommended For You", "Browse Library", "Saved & Completed", "Add Custom Resource"]
    )

    with tab_rec:
        refresh_clicked = st.button("Refresh Personalized Resource Recommendations", key="res_rec_refresh")
        rec_resp = get_resource_recommendations(token, refresh=refresh_clicked)
        if not handle_api_auth_error(rec_resp) and rec_resp.get("ok"):
            recs = (rec_resp.get("data") or {}).get("recommendations") or []
            if not recs:
                st.info("No resource recommendations generated yet. Upload notes or take a diagnostic assessment!")
            for rec in recs:
                with st.container(border=True):
                    st.markdown(
                        f"**{rec['title']}** (`{rec['priority_label'].upper()}` · {rec['difficulty_level']} · {rec['estimated_minutes']} min)"
                    )
                    st.caption(rec.get("reason", ""))
                    if rec.get("excerpt_preview"):
                        st.info(rec["excerpt_preview"])
                    if rec.get("source_url"):
                        st.markdown(f"[Open Verified Resource ↗]({rec['source_url']})")

    with tab_browse:
        c1, c2, c3 = st.columns(3)
        with c1:
            f_subj = st.selectbox("Subject", options=["All"] + list(subj_map.keys()), key="res_br_subj")
        with c2:
            f_diff = st.selectbox("Difficulty", options=["All", "Beginner", "Intermediate", "Advanced"], key="res_br_diff")
        with c3:
            f_search = st.text_input("Search keywords", key="res_br_search")

        br_resp = list_resources(
            token=token,
            subject_id=None if f_subj == "All" else subj_map[f_subj],
            difficulty=None if f_diff == "All" else f_diff,
            search=f_search,
        )
        if not handle_api_auth_error(br_resp) and br_resp.get("ok"):
            resources = (br_resp.get("data") or {}).get("resources") or []
            if not resources:
                st.info("No resources match your current filters.")
            for res in resources:
                rid = res["id"]
                with st.container(border=True):
                    a1, a2 = st.columns([4, 1.5])
                    with a1:
                        st.markdown(f"**{res['title']}** ({res['difficulty_level']} · {res['estimated_minutes']} min)")
                        st.caption(f"{res.get('subject_name', '')} | {render_resource_badges(res)}")
                        st.write(res["description"])
                        if res.get("source_url"):
                            st.markdown(f"[Open Link ↗]({res['source_url']})")
                    with a2:
                        if res.get("is_saved"):
                            if st.button("Unsave", key=f"res_unsave_{rid}", use_container_width=True):
                                unsave_resource(token, rid)
                                st.rerun()
                        else:
                            if st.button("Save", key=f"res_save_{rid}", use_container_width=True):
                                save_resource(token, rid)
                                st.rerun()
                        if res.get("is_completed"):
                            st.success("Studied ✅")
                        elif st.button("Mark Studied", key=f"res_comp_{rid}", use_container_width=True):
                            complete_resource(token, rid)
                            st.rerun()

    with tab_saved:
        sv_resp = list_saved_resources(token)
        if not handle_api_auth_error(sv_resp) and sv_resp.get("ok"):
            saved_list = (sv_resp.get("data") or {}).get("resources") or []
            if not saved_list:
                st.info("You have not bookmarked any resources yet.")
            for res in saved_list:
                with st.container(border=True):
                    st.markdown(f"**{res['title']}** — {'Studied ✅' if res.get('is_completed') else 'Saved 📌'}")
                    st.caption(render_resource_badges(res))
                    if res.get("source_url"):
                        st.markdown(f"[Open Link ↗]({res['source_url']})")

    with tab_add:
        st.caption("Manually added links are explicitly labeled **Custom Student Link · Unverified**.")
        if subj_map:
            add_subj = st.selectbox("Subject", options=list(subj_map.keys()), key="res_add_subj")
            top_r = get_subject_topics(token, subj_map[add_subj])
            top_map: dict[str, int | None] = {"Entire Subject": None}
            if top_r.get("ok") and isinstance(top_r.get("data"), dict):
                for t in top_r["data"].get("topics") or []:
                    top_map[t["name"]] = t["id"]
            add_top = st.selectbox("Topic", options=list(top_map.keys()), key="res_add_top")
            add_title = st.text_input("Title", max_chars=220, key="res_add_title")
            add_desc = st.text_area("Description", max_chars=1500, key="res_add_desc")
            add_url = st.text_input("External URL (must begin with https:// or http://)", key="res_add_url")
            add_diff = st.selectbox("Difficulty", options=["Beginner", "Intermediate", "Advanced"], index=1, key="res_add_diff")
            if st.button("Save Custom Resource", key="res_add_submit"):
                cr = create_custom_resource(
                    token,
                    {
                        "subject_id": subj_map[add_subj],
                        "topic_id": top_map[add_top],
                        "title": add_title,
                        "description": add_desc,
                        "source_url": add_url.strip() or None,
                        "difficulty_level": add_diff,
                    },
                )
                if not handle_api_auth_error(cr):
                    if cr.get("ok"):
                        st.success("Added custom resource (marked Unverified).")
                        st.rerun()
                    else:
                        st.error(cr.get("error") or "Invalid resource submission.")
