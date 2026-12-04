"""Reusable Plotly charts and knowledge badges for student performance analytics."""

from typing import Any

import streamlit as st


def apply_chart_theme(fig: Any, height: int = 320, showlegend: bool = True) -> Any:
    """Apply clean SaaS white-surface typography and grid styling to Plotly figures."""
    fig.update_layout(
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(family="Inter, -apple-system, BlinkMacSystemFont, Segoe UI, sans-serif", color="#1E293B", size=12),
        title_font=dict(size=14, color="#0F172A"),
        margin=dict(l=20, r=20, t=48, b=24),
        height=height,
        showlegend=showlegend,
    )
    fig.update_xaxes(showgrid=False, linecolor="#E2E8F0", tickfont=dict(color="#475569"))
    fig.update_yaxes(gridcolor="#F1F5F9", zerolinecolor="#E2E8F0", tickfont=dict(color="#475569"))
    return fig


def render_score_trend_chart(score_trend: list[dict[str, Any]]) -> None:
    """Render chronological assessment percentage trend using Plotly."""
    if not score_trend:
        st.info("Complete at least one assessment to view your score trend.")
        return

    import pandas as pd
    import plotly.express as px

    df = pd.DataFrame(score_trend)
    df["Attempt"] = [f"#{row['assessment_id']} ({row['subject_name']})" for _, row in df.iterrows()]
    fig = px.line(
        df,
        x="Attempt",
        y="percentage",
        markers=True,
        title="Assessment Score Trend (%)",
        labels={"percentage": "Score (%)", "Attempt": "Assessment Attempt"},
    )
    fig.update_traces(line_color="#4F46E5", line_width=2.5, marker_size=8, marker_color="#4F46E5")
    fig.update_yaxes(range=[0, 105])
    apply_chart_theme(fig, height=320, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)


def render_subject_performance_chart(subject_perf: list[dict[str, Any]]) -> None:
    """Render subject-wise average score bar chart using Plotly."""
    if not subject_perf:
        st.info("No subject-level assessment data recorded yet.")
        return

    import pandas as pd
    import plotly.express as px

    df = pd.DataFrame(subject_perf)
    fig = px.bar(
        df,
        x="subject_name",
        y="average_score_percentage",
        color="derived_knowledge_level",
        title="Subject-Wise Average Performance (%)",
        labels={
            "subject_name": "Subject",
            "average_score_percentage": "Average Score (%)",
            "derived_knowledge_level": "Level",
        },
        color_discrete_map={
            "Beginner": "#EF4444",
            "Intermediate": "#F59E0B",
            "Proficient": "#4F46E5",
            "Advanced": "#0D9488",
        },
    )
    fig.update_yaxes(range=[0, 105])
    apply_chart_theme(fig, height=320, showlegend=True)
    st.plotly_chart(fig, use_container_width=True)


def render_topic_mastery_chart(topic_perf: list[dict[str, Any]]) -> None:
    """Render horizontal topic mastery chart for assessed topics only."""
    if not topic_perf:
        st.info("No topic-level assessment data yet.")
        return

    import pandas as pd
    import plotly.express as px

    df = pd.DataFrame(topic_perf)
    fig = px.bar(
        df,
        x="accuracy_percentage",
        y="topic_name",
        orientation="h",
        color="status",
        title="Assessed Topic Mastery (%)",
        labels={
            "accuracy_percentage": "Accuracy (%)",
            "topic_name": "Topic",
            "status": "Status",
        },
        color_discrete_map={
            "Strong": "#0D9488",
            "Needs Revision": "#F59E0B",
            "Weak": "#EF4444",
        },
    )
    fig.update_xaxes(range=[0, 105])
    apply_chart_theme(fig, height=max(260, 46 * len(df)), showlegend=True)
    st.plotly_chart(fig, use_container_width=True)


def render_difficulty_accuracy_chart(diff_perf: list[dict[str, Any]]) -> None:
    """Render accuracy across Beginner, Intermediate, and Advanced questions."""
    if not diff_perf:
        return

    import pandas as pd
    import plotly.express as px

    df = pd.DataFrame(diff_perf)
    fig = px.bar(
        df,
        x="difficulty_level",
        y="accuracy_percentage",
        title="Accuracy by Difficulty Level (%)",
        labels={
            "difficulty_level": "Difficulty",
            "accuracy_percentage": "Accuracy (%)",
        },
        color="difficulty_level",
        color_discrete_map={
            "Beginner": "#818CF8",
            "Intermediate": "#4F46E5",
            "Advanced": "#3730A3",
        },
    )
    fig.update_yaxes(range=[0, 105])
    apply_chart_theme(fig, height=300, showlegend=False)
    st.plotly_chart(fig, use_container_width=True)


def render_strengths_weaknesses_summary(perf: dict[str, Any]) -> None:
    """Display strong, revision, and weak topics without blaming unassessed topics."""
    strong = perf.get("strong_topics") or []
    revision = perf.get("topics_requiring_revision") or []
    weak = perf.get("weak_topics") or []
    unassessed = perf.get("unassessed_topics_count", 0)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("##### Strong Topics")
        if strong:
            for item in strong:
                st.success(item)
        else:
            st.caption("None established yet.")
    with c2:
        st.markdown("##### Needs Revision")
        if revision:
            for item in revision:
                st.warning(item)
        else:
            st.caption("No topics currently in revision range.")
    with c3:
        st.markdown("##### Weak Topics")
        if weak:
            for item in weak:
                st.error(item)
        else:
            st.caption("No assessed weak topics.")

    if unassessed > 0:
        st.caption(
            f"Note: {unassessed} active topic(s) have not been assessed yet and are not classified as weaknesses."
        )
