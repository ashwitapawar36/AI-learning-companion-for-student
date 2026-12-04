"""Student login page."""

import streamlit as st

from frontend.components.ui_helpers import is_authenticated, navigate_to, set_auth_session
from frontend.utils.api_client import login_student


def render_login_page() -> None:
    """Render the student login form with navigation to registration."""
    if is_authenticated():
        st.info("You are already signed in.")
        if st.button("Go to Dashboard", type="primary"):
            navigate_to("Dashboard")
            st.rerun()
        return

    st.title("Student Login")
    st.caption("Sign in with your registered email and password to access your study dashboard.")

    if st.session_state.get("auth_notice"):
        st.info(st.session_state.pop("auth_notice"))

    with st.form("student_login_form", clear_on_submit=False):
        email = st.text_input("Email", placeholder="e.g., student@university.edu")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Login", type="primary", use_container_width=True)

    if submitted:
        if not email.strip() or not password:
            st.error("Please enter both your email and password.")
        else:
            result = login_student(email.strip().lower(), password)
            if result["ok"]:
                token = result["data"].get("access_token")
                student = result["data"].get("student")
                if token and student:
                    set_auth_session(token, student)
                    navigate_to("Dashboard")
                    st.rerun()
                else:
                    st.error("Login succeeded, but session token was missing in response.")
            else:
                st.error(result["error"] or "Login failed.")

    st.divider()
    col_text, col_btn = st.columns([3, 1])
    with col_text:
        st.write("New to AI Learning Companion? Create a free local student account.")
    with col_btn:
        if st.button("Go to Registration", use_container_width=True):
            navigate_to("Register")
            st.rerun()
