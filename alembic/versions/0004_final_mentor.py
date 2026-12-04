"""Phase 5 AI Mentor check-ins, recommendation log, and profile strategy override.

Revision ID: 0004_final_mentor
Revises: 0003_phase4
Create Date: 2026-12-04 22:35:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0004_final_mentor"
down_revision: str | Sequence[str] | None = "0003_phase4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _create_index_if_missing(table_name: str, index_name: str, columns: list[str]) -> None:
    bind = op.get_bind()
    existing = {idx["name"] for idx in sa.inspect(bind).get_indexes(table_name)}
    if index_name not in existing:
        op.create_index(index_name, table_name, columns, unique=False)


def upgrade() -> None:
    """Apply Phase 5 AI Mentor tables and column non-destructively."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "student_profiles" in tables:
        cols = {c["name"] for c in inspector.get_columns("student_profiles")}
        if "preferred_teaching_strategy" not in cols:
            op.add_column(
                "student_profiles",
                sa.Column("preferred_teaching_strategy", sa.String(length=48), nullable=True),
            )

    if "student_checkins" not in tables:
        op.create_table(
            "student_checkins",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=True),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("mood_state", sa.String(length=32), nullable=False),
            sa.Column("needs_simpler_explanation", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("needs_more_practice", sa.Boolean(), nullable=False, server_default=sa.text("false")),
            sa.Column("energy_level", sa.Integer(), nullable=True),
            sa.Column("notes", sa.Text(), nullable=True),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint(
                "mood_state IN ('confident', 'confused', 'overwhelmed', 'frustrated', 'tired', 'motivated')",
                name="ck_student_checkins_mood_state",
            ),
            sa.CheckConstraint(
                "energy_level IS NULL OR (energy_level >= 1 AND energy_level <= 5)",
                name="ck_student_checkins_energy_bounds",
            ),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
    _create_index_if_missing("student_checkins", "ix_student_checkins_student_id", ["student_id"])
    _create_index_if_missing("student_checkins", "ix_student_checkins_subject_id", ["subject_id"])
    _create_index_if_missing("student_checkins", "ix_student_checkins_topic_id", ["topic_id"])
    _create_index_if_missing("student_checkins", "ix_student_checkins_mood_state", ["mood_state"])
    _create_index_if_missing("student_checkins", "ix_student_checkins_is_active", ["is_active"])

    if "mentor_recommendations" not in tables:
        op.create_table(
            "mentor_recommendations",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("dedup_key", sa.String(length=160), nullable=False),
            sa.Column("action_type", sa.String(length=64), nullable=False),
            sa.Column("title", sa.String(length=220), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=True),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("priority", sa.String(length=16), nullable=False, server_default="medium"),
            sa.Column("reason", sa.Text(), nullable=False),
            sa.Column("evidence_summary", sa.Text(), nullable=False),
            sa.Column("suggested_next_step", sa.Text(), nullable=False),
            sa.Column("target_page", sa.String(length=80), nullable=False, server_default="AI Tutor"),
            sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
            sa.CheckConstraint("priority IN ('high', 'medium', 'low')", name="ck_mentor_recommendations_priority"),
            sa.CheckConstraint("status IN ('active', 'dismissed', 'completed')", name="ck_mentor_recommendations_status"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("student_id", "dedup_key", name="uq_mentor_recommendations_student_dedup"),
        )
    _create_index_if_missing("mentor_recommendations", "ix_mentor_recommendations_student_id", ["student_id"])
    _create_index_if_missing("mentor_recommendations", "ix_mentor_recommendations_subject_id", ["subject_id"])
    _create_index_if_missing("mentor_recommendations", "ix_mentor_recommendations_topic_id", ["topic_id"])
    _create_index_if_missing("mentor_recommendations", "ix_mentor_recommendations_status", ["status"])


def downgrade() -> None:
    """Revert Phase 5 AI Mentor additions cleanly."""
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    tables = set(inspector.get_table_names())

    if "mentor_recommendations" in tables:
        op.drop_table("mentor_recommendations")
    if "student_checkins" in tables:
        op.drop_table("student_checkins")
    if "student_profiles" in tables:
        cols = {c["name"] for c in inspector.get_columns("student_profiles")}
        if "preferred_teaching_strategy" in cols:
            op.drop_column("student_profiles", "preferred_teaching_strategy")
