"""Phase 1 baseline reconciliation and Phase 2 assessment/personalization schema.

Revision ID: 0001_phase2
Revises:
Create Date: 2026-12-04 13:52:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0001_phase2"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _ensure_phase1_tables(inspector: sa.Inspector) -> None:
    tables = set(inspector.get_table_names())

    if "students" not in tables:
        op.create_table(
            "students",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("full_name", sa.String(length=150), nullable=False),
            sa.Column("email", sa.String(length=255), nullable=False),
            sa.Column("hashed_password", sa.String(length=255), nullable=False),
            sa.Column("academic_level", sa.String(length=80), nullable=False),
            sa.Column("course_or_stream", sa.String(length=120), nullable=False, server_default=""),
            sa.Column("learning_preferences", sa.JSON(), nullable=False),
            sa.Column("account_status", sa.String(length=32), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_students_email", "students", ["email"], unique=True)
        op.create_index("ix_students_account_status", "students", ["account_status"], unique=False)

    if "student_profiles" not in tables:
        op.create_table(
            "student_profiles",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("bio", sa.Text(), nullable=True),
            sa.Column("preferred_learning_style", sa.String(length=60), nullable=False, server_default="Step-by-Step"),
            sa.Column("preferred_explanation_difficulty", sa.String(length=40), nullable=False, server_default="intermediate"),
            sa.Column("daily_study_goal", sa.Integer(), nullable=False, server_default="60"),
            sa.Column("areas_of_interest", sa.JSON(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint(
                "daily_study_goal >= 10 AND daily_study_goal <= 720",
                name="ck_student_profiles_daily_study_goal",
            ),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_student_profiles_student_id", "student_profiles", ["student_id"], unique=True)

    if "revoked_tokens" not in tables:
        op.create_table(
            "revoked_tokens",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("jti", sa.String(length=64), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("revoked_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_revoked_tokens_jti", "revoked_tokens", ["jti"], unique=True)
        op.create_index("ix_revoked_tokens_student_id", "revoked_tokens", ["student_id"], unique=False)


def _extend_student_profiles(inspector: sa.Inspector) -> None:
    existing_cols = {col["name"] for col in inspector.get_columns("student_profiles")}
    columns_to_add = [
        ("subjects_studied", sa.Column("subjects_studied", sa.JSON(), nullable=False, server_default="[]")),
        ("learning_objectives", sa.Column("learning_objectives", sa.Text(), nullable=True)),
        ("preferred_learning_language", sa.Column("preferred_learning_language", sa.String(length=60), nullable=False, server_default="English")),
        ("self_assessed_knowledge_level", sa.Column("self_assessed_knowledge_level", sa.String(length=40), nullable=False, server_default="Beginner")),
        ("difficult_subjects", sa.Column("difficult_subjects", sa.JSON(), nullable=False, server_default="[]")),
        ("difficult_topics", sa.Column("difficult_topics", sa.JSON(), nullable=False, server_default="[]")),
        ("preferred_learning_pace", sa.Column("preferred_learning_pace", sa.String(length=40), nullable=False, server_default="moderate")),
        ("academic_goals", sa.Column("academic_goals", sa.Text(), nullable=True)),
    ]
    for col_name, column in columns_to_add:
        if col_name not in existing_cols:
            op.add_column("student_profiles", column)


def upgrade() -> None:
    """Safely upgrade either a fresh database or an existing Phase 1 database."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)

    _ensure_phase1_tables(inspector)
    inspector = sa.inspect(bind)
    _extend_student_profiles(inspector)

    tables = set(inspector.get_table_names())

    if "subjects" not in tables:
        op.create_table(
            "subjects",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("name", sa.String(length=120), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("academic_level", sa.String(length=80), nullable=False, server_default="Undergraduate"),
            sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_subjects_name", "subjects", ["name"], unique=True)
        op.create_index("ix_subjects_is_active", "subjects", ["is_active"], unique=False)

    if "topics" not in tables:
        op.create_table(
            "topics",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("name", sa.String(length=150), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="Beginner"),
            sa.Column("prerequisite_topic_ids", sa.JSON(), nullable=False),
            sa.Column("sequence_order", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("subject_id", "name", name="uq_topics_subject_name"),
        )
        op.create_index("ix_topics_subject_id", "topics", ["subject_id"], unique=False)
        op.create_index("ix_topics_name", "topics", ["name"], unique=False)
        op.create_index("ix_topics_is_active", "topics", ["is_active"], unique=False)

    if "questions" not in tables:
        op.create_table(
            "questions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=False),
            sa.Column("question_hash", sa.String(length=64), nullable=False),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("option_a", sa.String(length=500), nullable=False),
            sa.Column("option_b", sa.String(length=500), nullable=False),
            sa.Column("option_c", sa.String(length=500), nullable=False),
            sa.Column("option_d", sa.String(length=500), nullable=False),
            sa.Column("correct_option", sa.String(length=1), nullable=False),
            sa.Column("explanation", sa.Text(), nullable=False),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False),
            sa.Column("marks", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("source_type", sa.String(length=32), nullable=False, server_default="seeded"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint("correct_option IN ('A', 'B', 'C', 'D')", name="ck_questions_correct_option"),
            sa.CheckConstraint("difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')", name="ck_questions_difficulty_level"),
            sa.CheckConstraint("marks > 0", name="ck_questions_positive_marks"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_questions_subject_id", "questions", ["subject_id"], unique=False)
        op.create_index("ix_questions_topic_id", "questions", ["topic_id"], unique=False)
        op.create_index("ix_questions_question_hash", "questions", ["question_hash"], unique=True)
        op.create_index("ix_questions_difficulty_level", "questions", ["difficulty_level"], unique=False)
        op.create_index("ix_questions_is_active", "questions", ["is_active"], unique=False)
        op.create_index(
            "ix_questions_subject_topic_diff_active",
            "questions",
            ["subject_id", "topic_id", "difficulty_level", "is_active"],
            unique=False,
        )

    if "assessment_sessions" not in tables:
        op.create_table(
            "assessment_sessions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False),
            sa.Column("requested_question_count", sa.Integer(), nullable=False),
            sa.Column("actual_question_count", sa.Integer(), nullable=False),
            sa.Column("question_ids", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="in_progress"),
            sa.Column("started_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint("status IN ('in_progress', 'completed')", name="ck_assessment_sessions_status"),
            sa.CheckConstraint("difficulty_level IN ('Beginner', 'Intermediate', 'Advanced', 'Mixed')", name="ck_assessment_sessions_difficulty"),
            sa.CheckConstraint("actual_question_count > 0", name="ck_assessment_sessions_question_count"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_assessment_sessions_student_id", "assessment_sessions", ["student_id"], unique=False)
        op.create_index("ix_assessment_sessions_subject_id", "assessment_sessions", ["subject_id"], unique=False)
        op.create_index("ix_assessment_sessions_topic_id", "assessment_sessions", ["topic_id"], unique=False)
        op.create_index("ix_assessment_sessions_status", "assessment_sessions", ["status"], unique=False)

    if "assessment_responses" not in tables:
        op.create_table(
            "assessment_responses",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("session_id", sa.Integer(), nullable=False),
            sa.Column("question_id", sa.Integer(), nullable=False),
            sa.Column("selected_option", sa.String(length=1), nullable=True),
            sa.Column("is_correct", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("marks_awarded", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("subject_name_snapshot", sa.String(length=120), nullable=False),
            sa.Column("topic_id_snapshot", sa.Integer(), nullable=False),
            sa.Column("topic_name_snapshot", sa.String(length=150), nullable=False),
            sa.Column("difficulty_snapshot", sa.String(length=32), nullable=False),
            sa.Column("question_text_snapshot", sa.Text(), nullable=False),
            sa.Column("option_a_snapshot", sa.String(length=500), nullable=False),
            sa.Column("option_b_snapshot", sa.String(length=500), nullable=False),
            sa.Column("option_c_snapshot", sa.String(length=500), nullable=False),
            sa.Column("option_d_snapshot", sa.String(length=500), nullable=False),
            sa.Column("correct_option_snapshot", sa.String(length=1), nullable=False),
            sa.Column("explanation_snapshot", sa.Text(), nullable=False),
            sa.Column("marks_snapshot", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("answered_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint(
                "selected_option IS NULL OR selected_option IN ('A', 'B', 'C', 'D')",
                name="ck_assessment_responses_selected_option",
            ),
            sa.CheckConstraint(
                "correct_option_snapshot IN ('A', 'B', 'C', 'D')",
                name="ck_assessment_responses_correct_snapshot",
            ),
            sa.ForeignKeyConstraint(["session_id"], ["assessment_sessions.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["question_id"], ["questions.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("session_id", "question_id", name="uq_assessment_response_session_q"),
        )
        op.create_index("ix_assessment_responses_session_id", "assessment_responses", ["session_id"], unique=False)
        op.create_index("ix_assessment_responses_question_id", "assessment_responses", ["question_id"], unique=False)

    if "assessment_results" not in tables:
        op.create_table(
            "assessment_results",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("session_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("subject_name_snapshot", sa.String(length=120), nullable=False),
            sa.Column("topic_name_snapshot", sa.String(length=150), nullable=True),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False),
            sa.Column("total_questions", sa.Integer(), nullable=False),
            sa.Column("answered_questions", sa.Integer(), nullable=False),
            sa.Column("unanswered_questions", sa.Integer(), nullable=False),
            sa.Column("correct_count", sa.Integer(), nullable=False),
            sa.Column("incorrect_count", sa.Integer(), nullable=False),
            sa.Column("earned_marks", sa.Integer(), nullable=False),
            sa.Column("total_marks", sa.Integer(), nullable=False),
            sa.Column("percentage", sa.Float(), nullable=False),
            sa.Column("derived_knowledge_level", sa.String(length=40), nullable=False),
            sa.Column("feedback_summary", sa.Text(), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["session_id"], ["assessment_sessions.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="RESTRICT"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_assessment_results_session_id", "assessment_results", ["session_id"], unique=True)
        op.create_index("ix_assessment_results_student_id", "assessment_results", ["student_id"], unique=False)
        op.create_index("ix_assessment_results_subject_id", "assessment_results", ["subject_id"], unique=False)
        op.create_index("ix_assessment_results_topic_id", "assessment_results", ["topic_id"], unique=False)

    if "learning_recommendations" not in tables:
        op.create_table(
            "learning_recommendations",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=True),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("category", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("subject_name", sa.String(length=120), nullable=True),
            sa.Column("topic_name", sa.String(length=150), nullable=True),
            sa.Column("priority_level", sa.String(length=16), nullable=False, server_default="medium"),
            sa.Column("suggested_difficulty", sa.String(length=32), nullable=False, server_default="Beginner"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint("priority_level IN ('high', 'medium', 'low')", name="ck_learning_recommendations_priority"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_learning_recommendations_student_id", "learning_recommendations", ["student_id"], unique=False)
        op.create_index("ix_learning_recommendations_subject_id", "learning_recommendations", ["subject_id"], unique=False)
        op.create_index("ix_learning_recommendations_topic_id", "learning_recommendations", ["topic_id"], unique=False)
        op.create_index("ix_learning_recommendations_category", "learning_recommendations", ["category"], unique=False)
        op.create_index("ix_learning_recommendations_is_active", "learning_recommendations", ["is_active"], unique=False)


def downgrade() -> None:
    """Roll back Phase 2 tables and student_profiles Phase 2 columns safely."""
    for table_name in (
        "learning_recommendations",
        "assessment_results",
        "assessment_responses",
        "assessment_sessions",
        "questions",
        "topics",
        "subjects",
    ):
        op.drop_table(table_name)

    for col_name in (
        "academic_goals",
        "preferred_learning_pace",
        "difficult_topics",
        "difficult_subjects",
        "self_assessed_knowledge_level",
        "preferred_learning_language",
        "learning_objectives",
        "subjects_studied",
    ):
        op.drop_column("student_profiles", col_name)
