"""Student registration page with clean centered educational SaaS layout."""

import streamlit as st

from frontend.components.ui_helpers import (
    ACADEMIC_LEVEL_OPTIONS,
    is_authenticated,
    navigate_to,
    set_auth_session,
)
from frontend.utils.api_client import register_student


def render_register_page() -> None:
    """Render the student account registration form."""
    if is_authenticated():
        st.info("You are already signed in.")
        if st.button("Go to Dashboard", type="primary"):
            navigate_to("Dashboard")
            st.rerun()
        return

    _, center_col, _ = st.columns([0.6, 2.8, 0.6])
    with center_col:
        st.markdown(
            """
            <div class="hero-card">
                <div class="hero-title">Create Your Student Account</div>
                <p class="hero-subtitle">
                    Set up your academic profile to unlock personalized tutoring, diagnostics, study plans, and adaptive mentoring.
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )

        with st.container(border=True):
            with st.form("student_register_form", clear_on_submit=False):
                full_name = st.text_input("Full name", placeholder="e.g., Ashwita Pawar")
                email = st.text_input("Email", placeholder="e.g., student@university.edu")

                col_pw1, col_pw2 = st.columns(2)
                with col_pw1:
                    password = st.text_input(
                        "Password",
                        type="password",
                        help="Minimum 8 characters, including at least one letter and one number.",
                    )
                with col_pw2:
                    confirm_password = st.text_input("Confirm password", type="password")

                col_acad1, col_acad2 = st.columns(2)
                with col_acad1:
                    academic_level = st.selectbox("Academic level", options=ACADEMIC_LEVEL_OPTIONS, index=1)
                with col_acad2:
                    course_or_stream = st.text_input(
                        "Course / stream",
                        placeholder="e.g., Computer Science & Engineering",
                    )

                submitted = st.form_submit_button("Register", type="primary", use_container_width=True)

            if submitted:
                if len(full_name.strip()) < 2:
                    st.error("Please enter your full name (at least 2 characters).")
                elif not email.strip():
                    st.error("Please enter a valid email address.")
                elif len(password) < 8:
                    st.error("Password must be at least 8 characters long.")
                elif password != confirm_password:
                    st.error("Password and Confirm password do not match.")
                else:
                    result = register_student(
                        {
                            "full_name": full_name.strip(),
                            "email": email.strip().lower(),
                            "password": password,
                            "academic_level": academic_level,
                            "course_or_stream": course_or_stream.strip(),
                        }
                    )
                    if result["ok"]:
                        token = result["data"].get("access_token")
                        student = result["data"].get("student")
                        if token and student:
                            set_auth_session(token, student)
                            navigate_to("Dashboard")
                            st.rerun()
                        else:
                            st.error("Registration succeeded, but session token was missing in response.")
                    else:
                        st.error(result["error"] or "Registration failed.")

        st.divider()
        nav_col1, nav_col2 = st.columns([2.5, 1.3])
        with nav_col1:
            st.caption("Already registered?")
        with nav_col2:
            if st.button("Back to Login", use_container_width=True):
                navigate_to("Login")
                st.rerun()
