"""Streamlit frontend entry point for the AI Learning Companion (Phase 0)."""

import streamlit as st

from frontend.utils.api_client import DEFAULT_BACKEND_URL, fetch_endpoint

st.set_page_config(
    page_title="AI Learning Companion",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    .hero-card {
        background: linear-gradient(135deg, #EEF2FF 0%, #E0E7FF 100%);
        border: 1px solid #C7D2FE;
        border-radius: 12px;
        padding: 1.5rem 1.75rem;
        margin-bottom: 1.5rem;
    }
    .hero-title {
        color: #1E1B4B;
        font-size: 1.85rem;
        font-weight: 700;
        margin: 0 0 0.4rem 0;
    }
    .hero-subtitle {
        color: #312E81;
        font-size: 1rem;
        margin: 0;
        line-height: 1.5;
    }
    .feature-card {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-left: 4px solid #4F46E5;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.75rem;
    }
    .feature-title {
        color: #0F172A;
        font-weight: 600;
        font-size: 1rem;
        margin-bottom: 0.25rem;
    }
    .feature-desc {
        color: #475569;
        font-size: 0.9rem;
        margin: 0;
    }
    .badge-planned {
        display: inline-block;
        background-color: #EEF2FF;
        color: #4338CA;
        font-size: 0.75rem;
        font-weight: 600;
        padding: 0.15rem 0.5rem;
        border-radius: 999px;
        margin-left: 0.4rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

PLANNED_FEATURES = [
    (
        "AI Tutor",
        "Phase 2",
        "Personalized academic explanations adapted to your current understanding and learning pace.",
    ),
    (
        "Study Materials",
        "Phase 2",
        "Upload textbooks, lecture notes, and PDFs for grounded RAG doubt resolution.",
    ),
    (
        "Practice and Quizzes",
        "Phase 3",
        "Targeted practice questions with instant feedback and concept explanations.",
    ),
    (
        "Study Planner",
        "Phase 3",
        "Recommended learning resources and personalized study schedules.",
    ),
    (
        "My Progress",
        "Phase 4",
        "Visual learning analytics tracking strengths, weaknesses, and mastery over time.",
    ),
    (
        "AI Mentor",
        "Phase 5",
        "Proactive mentoring that anticipates learning difficulties and adapts teaching strategies.",
    ),
]

NAVIGATION_PAGES = [
    "Dashboard",
    "AI Tutor",
    "Study Materials",
    "Practice and Quizzes",
    "Study Planner",
    "My Progress",
    "AI Mentor",
]


def render_sidebar() -> str:
    """Render sidebar navigation and phase status summary."""
    with st.sidebar:
        st.title("🎓 Learning Companion")
        st.caption("Phase 0: Environment & Foundation")
        st.divider()
        selected_page = st.radio(
            "Navigation",
            options=NAVIGATION_PAGES,
            index=0,
            format_func=lambda name: name if name == "Dashboard" else f"{name} (Planned)",
        )
        st.divider()
        st.caption(f"Backend URL: `{DEFAULT_BACKEND_URL}`")
    return selected_page


def render_dashboard() -> None:
    """Render the Phase 0 landing dashboard with live health checks."""
    st.markdown(
        """
        <div class="hero-card">
            <div class="hero-title">AI Learning Companion for Students</div>
            <p class="hero-subtitle">
                Welcome! Your local AI-powered study workspace is initialized and ready for Phase 0 verification.
                This companion is designed to deliver personalized academic explanations, textbook-grounded RAG Q&amp;A,
                adaptive practice, progress analytics, and proactive AI mentoring.
            </p>
        </div>
        """,
        unsafe_allow_html=True,
    )

    header_col, refresh_col = st.columns([5, 1])
    with header_col:
        st.subheader("System Connectivity")
    with refresh_col:
        st.button("Refresh Status", use_container_width=True)

    backend_health = fetch_endpoint("/health")
    db_health = (
        fetch_endpoint("/health/database")
        if backend_health["reachable"]
        else {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": "Skipped because the FastAPI backend is not reachable.",
        }
    )

    col_api, col_db = st.columns(2)

    with col_api:
        st.markdown("#### FastAPI Backend")
        if backend_health["reachable"] and backend_health["ok"]:
            app_label = backend_health["data"].get("application", "AI Learning Companion")
            st.success(f"Connected — `{app_label}` responded with HTTP {backend_health['status_code']}.")
        elif backend_health["reachable"]:
            st.warning(f"Backend responded with HTTP {backend_health['status_code']}.")
        else:
            st.error(backend_health["error"] or "Backend unavailable.")
            st.info(
                "Start the backend in a terminal:\n\n"
                "`scripts\\start_backend.ps1` or `.venv\\Scripts\\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000`"
            )

    with col_db:
        st.markdown("#### PostgreSQL Database")
        if not backend_health["reachable"]:
            st.warning("Status unknown — start the FastAPI backend to verify PostgreSQL connectivity.")
        elif db_health["reachable"] and db_health["ok"]:
            detail = db_health["data"].get("detail", "Database connection successful.")
            st.success(f"Connected — {detail}")
        else:
            detail = db_health["data"].get("detail") or db_health["error"] or "Database unavailable."
            st.error(f"Unavailable (HTTP {db_health['status_code']}) — {detail}")

    st.divider()
    st.subheader("Planned Features Roadmap")
    st.caption("Only the Dashboard connectivity view is active in Phase 0. Upcoming modules are listed below.")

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


def render_planned_page(page_name: str) -> None:
    """Display a clear placeholder for pages scheduled in later phases."""
    matched = next((item for item in PLANNED_FEATURES if item[0] == page_name), None)
    phase_label = matched[1] if matched else "Future Phase"
    description = matched[2] if matched else "This feature is scheduled for a future development phase."

    st.title(page_name)
    st.info(f"**Planned Feature ({phase_label}):** This module is not implemented in Phase 0.")
    st.write(description)
    st.write("Return to **Dashboard** in the sidebar to inspect live backend and database status.")


def main() -> None:
    """Run the Streamlit UI."""
    selected_page = render_sidebar()
    if selected_page == "Dashboard":
        render_dashboard()
    else:
        render_planned_page(selected_page)


if __name__ == "__main__":
    main()
