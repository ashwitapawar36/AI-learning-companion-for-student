"""Phase 4 tables for goals, study availability, plans, resources, practice, revision, sessions, reminders.

Revision ID: 0003_phase4
Revises: 0002_phase3
Create Date: 2026-12-04 20:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003_phase4"
down_revision: str | Sequence[str] | None = "0002_phase3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _create_index_if_missing(table_name: str, index_name: str, columns: list[str]) -> None:
    bind = op.get_bind()
    existing = {idx["name"] for idx in sa.inspect(bind).get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=False)


def upgrade() -> None:
    """Create Phase 4 tables safely without altering Phase 0-3 data."""
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())

    if "academic_goals" not in tables:
        op.create_table(
            "academic_goals",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("description", sa.Text(), nullable=True),
            sa.Column("category", sa.String(length=48), nullable=False, server_default="improve_subject"),
            sa.Column("target_date", sa.Date(), nullable=True),
            sa.Column("target_score", sa.Float(), nullable=True),
            sa.Column("target_minutes", sa.Integer(), nullable=True),
            sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
            sa.Column("progress_percentage", sa.Float(), nullable=False, server_default="0.0"),
            sa.Column("progress_source", sa.String(length=32), nullable=False, server_default="auto_calculated"),
            sa.Column("manual_completed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "category IN ('improve_subject', 'complete_topic', 'exam_prep', "
                "'improve_score', 'revise_subject', 'learn_concept', 'complete_materials')",
                name="ck_academic_goals_category",
            ),
            sa.CheckConstraint("priority IN ('high', 'medium', 'low')", name="ck_academic_goals_priority"),
            sa.CheckConstraint("status IN ('active', 'paused', 'completed')", name="ck_academic_goals_status"),
            sa.CheckConstraint(
                "progress_percentage >= 0.0 AND progress_percentage <= 100.0",
                name="ck_academic_goals_progress_bounds",
            ),
            sa.CheckConstraint(
                "target_score IS NULL OR (target_score >= 0.0 AND target_score <= 100.0)",
                name="ck_academic_goals_target_score_bounds",
            ),
            sa.CheckConstraint(
                "progress_source IN ('auto_calculated', 'manual_completed', 'hybrid')",
                name="ck_academic_goals_progress_source",
            ),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("academic_goals", "ix_academic_goals_student_id", ["student_id"])
    _create_index_if_missing("academic_goals", "ix_academic_goals_subject_id", ["subject_id"])
    _create_index_if_missing("academic_goals", "ix_academic_goals_topic_id", ["topic_id"])
    _create_index_if_missing("academic_goals", "ix_academic_goals_target_date", ["target_date"])
    _create_index_if_missing("academic_goals", "ix_academic_goals_status", ["status"])

    if "study_availability" not in tables:
        op.create_table(
            "study_availability",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("weekday_minutes", sa.Integer(), nullable=False, server_default="60"),
            sa.Column("weekend_minutes", sa.Integer(), nullable=False, server_default="90"),
            sa.Column("available_days", sa.JSON(), nullable=False),
            sa.Column("preferred_sessions", sa.JSON(), nullable=False),
            sa.Column("max_session_minutes", sa.Integer(), nullable=False, server_default="45"),
            sa.Column("break_minutes", sa.Integer(), nullable=False, server_default="5"),
            sa.Column("breaks_count_toward_budget", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("weekly_target_minutes", sa.Integer(), nullable=False, server_default="420"),
            sa.Column("exam_dates", sa.JSON(), nullable=False),
            sa.Column("unavailable_dates", sa.JSON(), nullable=False),
            sa.Column("timezone_name", sa.String(length=64), nullable=False, server_default="UTC"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("weekday_minutes >= 0 AND weekday_minutes <= 720", name="ck_study_availability_weekday_minutes"),
            sa.CheckConstraint("weekend_minutes >= 0 AND weekend_minutes <= 720", name="ck_study_availability_weekend_minutes"),
            sa.CheckConstraint("max_session_minutes >= 10 AND max_session_minutes <= 240", name="ck_study_availability_max_session"),
            sa.CheckConstraint("break_minutes >= 0 AND break_minutes <= 60", name="ck_study_availability_break_minutes"),
            sa.CheckConstraint("weekly_target_minutes >= 0 AND weekly_target_minutes <= 5040", name="ck_study_availability_weekly_target"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id"),
        )
    _create_index_if_missing("study_availability", "ix_study_availability_student_id", ["student_id"])

    if "learning_resources" not in tables:
        op.create_table(
            "learning_resources",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("document_id", sa.Integer(), nullable=True),
            sa.Column("conversation_id", sa.Integer(), nullable=True),
            sa.Column("created_by_student_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("resource_type", sa.String(length=48), nullable=False),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="Intermediate"),
            sa.Column("estimated_minutes", sa.Integer(), nullable=False, server_default="20"),
            sa.Column("source_type", sa.String(length=48), nullable=False, server_default="curated_verified"),
            sa.Column("source_url", sa.String(length=500), nullable=True),
            sa.Column("content_excerpt", sa.Text(), nullable=True),
            sa.Column("verification_status", sa.String(length=32), nullable=False, server_default="unverified"),
            sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "resource_type IN ('uploaded_textbook', 'lecture_notes', 'study_guide', "
                "'topic_summary', 'official_docs', 'article', 'video', 'practice_exercise', "
                "'ai_explanation', 'saved_tutor_answer')",
                name="ck_learning_resources_type",
            ),
            sa.CheckConstraint("difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')", name="ck_learning_resources_difficulty"),
            sa.CheckConstraint(
                "source_type IN ('curated_verified', 'student_document', 'tutor_explanation', 'student_custom', 'ai_generated')",
                name="ck_learning_resources_source_type",
            ),
            sa.CheckConstraint("verification_status IN ('verified', 'unverified', 'source_deleted')", name="ck_learning_resources_verification"),
            sa.CheckConstraint("estimated_minutes > 0", name="ck_learning_resources_minutes"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["conversation_id"], ["chat_conversations.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["created_by_student_id"], ["students.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("learning_resources", "ix_learning_resources_subject_id", ["subject_id"])
    _create_index_if_missing("learning_resources", "ix_learning_resources_topic_id", ["topic_id"])
    _create_index_if_missing("learning_resources", "ix_learning_resources_document_id", ["document_id"])
    _create_index_if_missing("learning_resources", "ix_learning_resources_conversation_id", ["conversation_id"])
    _create_index_if_missing("learning_resources", "ix_learning_resources_created_by_student_id", ["created_by_student_id"])
    _create_index_if_missing("learning_resources", "ix_learning_resources_is_active", ["is_active"])

    if "saved_resources" not in tables:
        op.create_table(
            "saved_resources",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("resource_id", sa.Integer(), nullable=False),
            sa.Column("is_saved", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("is_completed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["resource_id"], ["learning_resources.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id", "resource_id", name="uq_saved_resources_student_res"),
        )
    _create_index_if_missing("saved_resources", "ix_saved_resources_student_id", ["student_id"])
    _create_index_if_missing("saved_resources", "ix_saved_resources_resource_id", ["resource_id"])

    if "resource_recommendations" not in tables:
        op.create_table(
            "resource_recommendations",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("resource_id", sa.Integer(), nullable=True),
            sa.Column("subject_id", sa.Integer(), nullable=True),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("document_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="Intermediate"),
            sa.Column("estimated_minutes", sa.Integer(), nullable=False, server_default="20"),
            sa.Column("priority_score", sa.Float(), nullable=False, server_default="0.5"),
            sa.Column("priority_label", sa.String(length=16), nullable=False, server_default="medium"),
            sa.Column("excerpt_preview", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("priority_label IN ('high', 'medium', 'low')", name="ck_resource_recommendations_priority"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["resource_id"], ["learning_resources.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("resource_recommendations", "ix_resource_recommendations_student_id", ["student_id"])
    _create_index_if_missing("resource_recommendations", "ix_resource_recommendations_resource_id", ["resource_id"])
    _create_index_if_missing("resource_recommendations", "ix_resource_recommendations_subject_id", ["subject_id"])
    _create_index_if_missing("resource_recommendations", "ix_resource_recommendations_topic_id", ["topic_id"])
    _create_index_if_missing("resource_recommendations", "ix_resource_recommendations_document_id", ["document_id"])
    _create_index_if_missing("resource_recommendations", "ix_resource_recommendations_is_active", ["is_active"])

    if "study_plans" not in tables:
        op.create_table(
            "study_plans",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("goal_id", sa.Integer(), nullable=True),
            sa.Column("plan_type", sa.String(length=32), nullable=False, server_default="weekly"),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("start_date", sa.Date(), nullable=False),
            sa.Column("end_date", sa.Date(), nullable=False),
            sa.Column("planned_total_minutes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
            sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("capacity_warning", sa.Text(), nullable=True),
            sa.Column("summary_text", sa.Text(), nullable=True),
            sa.Column("explanation_source", sa.String(length=32), nullable=False, server_default="deterministic"),
            sa.Column("pending_reschedule_json", sa.JSON(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("plan_type IN ('daily', 'weekly', 'custom', 'exam_prep', 'revision')", name="ck_study_plans_type"),
            sa.CheckConstraint("status IN ('active', 'completed', 'archived')", name="ck_study_plans_status"),
            sa.CheckConstraint("planned_total_minutes >= 0", name="ck_study_plans_minutes"),
            sa.CheckConstraint("end_date >= start_date", name="ck_study_plans_date_range"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["goal_id"], ["academic_goals.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("study_plans", "ix_study_plans_student_id", ["student_id"])
    _create_index_if_missing("study_plans", "ix_study_plans_goal_id", ["goal_id"])
    _create_index_if_missing("study_plans", "ix_study_plans_start_date", ["start_date"])
    _create_index_if_missing("study_plans", "ix_study_plans_end_date", ["end_date"])
    _create_index_if_missing("study_plans", "ix_study_plans_status", ["status"])

    if "study_plan_activities" not in tables:
        op.create_table(
            "study_plan_activities",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("plan_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("goal_id", sa.Integer(), nullable=True),
            sa.Column("resource_id", sa.Integer(), nullable=True),
            sa.Column("document_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("description", sa.Text(), nullable=False),
            sa.Column("activity_type", sa.String(length=48), nullable=False),
            sa.Column("scheduled_date", sa.Date(), nullable=False),
            sa.Column("slot_order", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("estimated_minutes", sa.Integer(), nullable=False, server_default="25"),
            sa.Column("priority_score", sa.Float(), nullable=False, server_default="0.5"),
            sa.Column("priority_label", sa.String(length=16), nullable=False, server_default="medium"),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("resource_unavailable", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="pending"),
            sa.Column("is_manually_edited", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("rescheduled_from_date", sa.Date(), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "activity_type IN ('concept_study', 'read_material', 'ai_tutor_doubt', "
                "'practice_questions', 'diagnostic_assessment', 'review_incorrect', "
                "'spaced_revision', 'knowledge_check')",
                name="ck_study_plan_activities_type",
            ),
            sa.CheckConstraint("priority_label IN ('high', 'medium', 'low')", name="ck_study_plan_activities_priority"),
            sa.CheckConstraint("status IN ('pending', 'in_progress', 'completed', 'missed', 'skipped')", name="ck_study_plan_activities_status"),
            sa.CheckConstraint("estimated_minutes > 0", name="ck_study_plan_activities_minutes"),
            sa.ForeignKeyConstraint(["plan_id"], ["study_plans.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["goal_id"], ["academic_goals.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["resource_id"], ["learning_resources.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("plan_id", "scheduled_date", "slot_order", name="uq_study_plan_activity_slot"),
        )
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_plan_id", ["plan_id"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_student_id", ["student_id"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_subject_id", ["subject_id"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_topic_id", ["topic_id"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_goal_id", ["goal_id"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_resource_id", ["resource_id"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_document_id", ["document_id"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_scheduled_date", ["scheduled_date"])
    _create_index_if_missing("study_plan_activities", "ix_study_plan_activities_status", ["status"])

    if "practice_questions" not in tables:
        op.create_table(
            "practice_questions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=False),
            sa.Column("document_id", sa.Integer(), nullable=True),
            sa.Column("question_hash", sa.String(length=64), nullable=False),
            sa.Column("question_type", sa.String(length=32), nullable=False, server_default="mcq"),
            sa.Column("question_text", sa.Text(), nullable=False),
            sa.Column("options_json", sa.JSON(), nullable=True),
            sa.Column("correct_answer", sa.String(length=500), nullable=False),
            sa.Column("accepted_answers_json", sa.JSON(), nullable=True),
            sa.Column("hint", sa.Text(), nullable=True),
            sa.Column("explanation", sa.Text(), nullable=False),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="Intermediate"),
            sa.Column("source_citation", sa.String(length=300), nullable=False),
            sa.Column("source_excerpt", sa.Text(), nullable=True),
            sa.Column("source_deleted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("model_name", sa.String(length=80), nullable=False),
            sa.Column("validation_status", sa.String(length=32), nullable=False, server_default="source_supported"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("question_type IN ('mcq', 'true_false', 'fill_blank', 'short_answer')", name="ck_practice_questions_type"),
            sa.CheckConstraint("difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')", name="ck_practice_questions_difficulty"),
            sa.CheckConstraint("validation_status IN ('schema_validated', 'source_supported', 'human_reviewed', 'rejected')", name="ck_practice_questions_validation"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id", "question_hash", name="uq_practice_questions_student_hash"),
        )
    _create_index_if_missing("practice_questions", "ix_practice_questions_student_id", ["student_id"])
    _create_index_if_missing("practice_questions", "ix_practice_questions_subject_id", ["subject_id"])
    _create_index_if_missing("practice_questions", "ix_practice_questions_topic_id", ["topic_id"])
    _create_index_if_missing("practice_questions", "ix_practice_questions_document_id", ["document_id"])
    _create_index_if_missing("practice_questions", "ix_practice_questions_question_hash", ["question_hash"])
    _create_index_if_missing("practice_questions", "ix_practice_questions_is_active", ["is_active"])

    if "practice_sessions" not in tables:
        op.create_table(
            "practice_sessions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="Intermediate"),
            sa.Column("requested_count", sa.Integer(), nullable=False),
            sa.Column("actual_count", sa.Integer(), nullable=False),
            sa.Column("question_snapshots", sa.JSON(), nullable=False),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="in_progress"),
            sa.Column("score_percentage", sa.Float(), nullable=True),
            sa.Column("correct_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("recommended_next_difficulty", sa.String(length=32), nullable=True),
            sa.Column("adaptation_reason", sa.Text(), nullable=True),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')", name="ck_practice_sessions_difficulty"),
            sa.CheckConstraint("status IN ('in_progress', 'completed')", name="ck_practice_sessions_status"),
            sa.CheckConstraint("actual_count > 0", name="ck_practice_sessions_actual_count"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("practice_sessions", "ix_practice_sessions_student_id", ["student_id"])
    _create_index_if_missing("practice_sessions", "ix_practice_sessions_subject_id", ["subject_id"])
    _create_index_if_missing("practice_sessions", "ix_practice_sessions_topic_id", ["topic_id"])
    _create_index_if_missing("practice_sessions", "ix_practice_sessions_status", ["status"])

    if "practice_responses" not in tables:
        op.create_table(
            "practice_responses",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("session_id", sa.Integer(), nullable=False),
            sa.Column("slot_index", sa.Integer(), nullable=False),
            sa.Column("source_kind", sa.String(length=32), nullable=False),
            sa.Column("bank_question_id", sa.Integer(), nullable=True),
            sa.Column("practice_question_id", sa.Integer(), nullable=True),
            sa.Column("student_answer", sa.Text(), nullable=True),
            sa.Column("is_correct", sa.Boolean(), nullable=True),
            sa.Column("grading_mode", sa.String(length=32), nullable=False, server_default="deterministic"),
            sa.Column("feedback_text", sa.Text(), nullable=True),
            sa.Column("attempt_number", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("answered_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("source_kind IN ('question_bank', 'rag_generated')", name="ck_practice_responses_source_kind"),
            sa.CheckConstraint("grading_mode IN ('deterministic', 'ai_assisted', 'self_check')", name="ck_practice_responses_grading_mode"),
            sa.ForeignKeyConstraint(["session_id"], ["practice_sessions.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["bank_question_id"], ["questions.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["practice_question_id"], ["practice_questions.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("session_id", "slot_index", "attempt_number", name="uq_practice_resp_slot_attempt"),
        )
    _create_index_if_missing("practice_responses", "ix_practice_responses_session_id", ["session_id"])

    if "revision_schedules" not in tables:
        op.create_table(
            "revision_schedules",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=False),
            sa.Column("interval_step", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("current_interval_days", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("last_reviewed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("next_review_date", sa.Date(), nullable=False),
            sa.Column("last_rating", sa.String(length=16), nullable=True),
            sa.Column("repetition_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("successful_recalls", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("interval_step >= 0", name="ck_revision_schedules_step"),
            sa.CheckConstraint("current_interval_days >= 1", name="ck_revision_schedules_interval"),
            sa.CheckConstraint("last_rating IS NULL OR last_rating IN ('Again', 'Hard', 'Good', 'Easy')", name="ck_revision_schedules_rating"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id", "topic_id", name="uq_revision_schedules_student_topic"),
        )
    _create_index_if_missing("revision_schedules", "ix_revision_schedules_student_id", ["student_id"])
    _create_index_if_missing("revision_schedules", "ix_revision_schedules_subject_id", ["subject_id"])
    _create_index_if_missing("revision_schedules", "ix_revision_schedules_topic_id", ["topic_id"])
    _create_index_if_missing("revision_schedules", "ix_revision_schedules_next_review_date", ["next_review_date"])

    if "revision_history" not in tables:
        op.create_table(
            "revision_history",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("schedule_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=False),
            sa.Column("completed_for_date", sa.Date(), nullable=False),
            sa.Column("review_date", sa.Date(), nullable=False),
            sa.Column("rating", sa.String(length=16), nullable=False),
            sa.Column("previous_interval_days", sa.Integer(), nullable=False),
            sa.Column("next_interval_days", sa.Integer(), nullable=False),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("rating IN ('Again', 'Hard', 'Good', 'Easy')", name="ck_revision_history_rating"),
            sa.CheckConstraint("previous_interval_days >= 1", name="ck_revision_history_prev_interval"),
            sa.CheckConstraint("next_interval_days >= 1", name="ck_revision_history_next_interval"),
            sa.ForeignKeyConstraint(["schedule_id"], ["revision_schedules.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("schedule_id", "completed_for_date", name="uq_revision_history_cycle"),
        )
    _create_index_if_missing("revision_history", "ix_revision_history_schedule_id", ["schedule_id"])
    _create_index_if_missing("revision_history", "ix_revision_history_student_id", ["student_id"])
    _create_index_if_missing("revision_history", "ix_revision_history_topic_id", ["topic_id"])
    _create_index_if_missing("revision_history", "ix_revision_history_review_date", ["review_date"])

    if "study_sessions" not in tables:
        op.create_table(
            "study_sessions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=True),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("activity_id", sa.Integer(), nullable=True),
            sa.Column("entry_mode", sa.String(length=16), nullable=False, server_default="timer"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
            sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("last_resumed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("ended_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("accumulated_seconds", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("duration_minutes", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("planned_minutes", sa.Integer(), nullable=True),
            sa.Column("was_confirmed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("entry_mode IN ('timer', 'manual')", name="ck_study_sessions_entry_mode"),
            sa.CheckConstraint("status IN ('active', 'paused', 'completed', 'abandoned')", name="ck_study_sessions_status"),
            sa.CheckConstraint("accumulated_seconds >= 0", name="ck_study_sessions_seconds"),
            sa.CheckConstraint("duration_minutes >= 0", name="ck_study_sessions_duration_minutes"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["activity_id"], ["study_plan_activities.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("study_sessions", "ix_study_sessions_student_id", ["student_id"])
    _create_index_if_missing("study_sessions", "ix_study_sessions_subject_id", ["subject_id"])
    _create_index_if_missing("study_sessions", "ix_study_sessions_topic_id", ["topic_id"])
    _create_index_if_missing("study_sessions", "ix_study_sessions_activity_id", ["activity_id"])
    _create_index_if_missing("study_sessions", "ix_study_sessions_status", ["status"])

    if "study_reminders" not in tables:
        op.create_table(
            "study_reminders",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("reminder_type", sa.String(length=48), nullable=False),
            sa.Column("dedup_key", sa.String(length=160), nullable=False),
            sa.Column("reference_type", sa.String(length=48), nullable=False),
            sa.Column("reference_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("message", sa.Text(), nullable=False),
            sa.Column("due_at", sa.DateTime(timezone=True), nullable=False),
            sa.Column("is_overdue", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
            sa.Column("dismissed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "reminder_type IN ('upcoming_activity', 'overdue_activity', 'revision_due', "
                "'exam_upcoming', 'goal_deadline', 'weekly_target')",
                name="ck_study_reminders_type",
            ),
            sa.CheckConstraint("status IN ('active', 'dismissed', 'completed')", name="ck_study_reminders_status"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id", "dedup_key", name="uq_study_reminders_student_dedup"),
        )
    _create_index_if_missing("study_reminders", "ix_study_reminders_student_id", ["student_id"])
    _create_index_if_missing("study_reminders", "ix_study_reminders_reminder_type", ["reminder_type"])
    _create_index_if_missing("study_reminders", "ix_study_reminders_due_at", ["due_at"])
    _create_index_if_missing("study_reminders", "ix_study_reminders_status", ["status"])


def downgrade() -> None:
    """Drop Phase 4 tables in reverse FK dependency order."""
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())
    for table_name in (
        "study_reminders",
        "study_sessions",
        "revision_history",
        "revision_schedules",
        "practice_responses",
        "practice_sessions",
        "practice_questions",
        "study_plan_activities",
        "study_plans",
        "resource_recommendations",
        "saved_resources",
        "learning_resources",
        "study_availability",
        "academic_goals",
    ):
        if table_name in tables:
            op.drop_table(table_name)
