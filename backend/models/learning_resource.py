"""SQLAlchemy ORM models for Personalized Learning Resources, Saved State, and Recommendations."""

from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class LearningResource(Base):
    """Curated, uploaded-document-linked, or tutor-derived learning resource."""

    __tablename__ = "learning_resources"
    __table_args__ = (
        CheckConstraint(
            "resource_type IN ('uploaded_textbook', 'lecture_notes', 'study_guide', "
            "'topic_summary', 'official_docs', 'article', 'video', 'practice_exercise', "
            "'ai_explanation', 'saved_tutor_answer')",
            name="ck_learning_resources_type",
        ),
        CheckConstraint(
            "difficulty_level IN ('Beginner', 'Intermediate', 'Advanced')",
            name="ck_learning_resources_difficulty",
        ),
        CheckConstraint(
            "source_type IN ('curated_verified', 'student_document', 'tutor_explanation', "
            "'student_custom', 'ai_generated')",
            name="ck_learning_resources_source_type",
        ),
        CheckConstraint(
            "verification_status IN ('verified', 'unverified', 'source_deleted')",
            name="ck_learning_resources_verification",
        ),
        CheckConstraint("estimated_minutes > 0", name="ck_learning_resources_minutes"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    subject_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("subjects.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    topic_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    document_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    conversation_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("chat_conversations.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_by_student_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    resource_type: Mapped[str] = mapped_column(String(48), nullable=False)
    difficulty_level: Mapped[str] = mapped_column(String(32), nullable=False, default="Intermediate")
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    source_type: Mapped[str] = mapped_column(String(48), nullable=False, default="curated_verified")
    source_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    content_excerpt: Mapped[str | None] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(String(32), nullable=False, default="unverified")
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
    )


class SavedResource(Base):
    """Per-student bookmark and completion record for a LearningResource."""

    __tablename__ = "saved_resources"
    __table_args__ = (
        UniqueConstraint("student_id", "resource_id", name="uq_saved_resources_student_res"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resource_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("learning_resources.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    is_saved: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
    )


class ResourceRecommendation(Base):
    """Personalized resource recommendation backed by Phase 2 rules and Phase 3 RAG."""

    __tablename__ = "resource_recommendations"
    __table_args__ = (
        CheckConstraint(
            "priority_label IN ('high', 'medium', 'low')",
            name="ck_resource_recommendations_priority",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    resource_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("learning_resources.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    subject_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("subjects.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    topic_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("topics.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    document_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("documents.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(220), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    difficulty_level: Mapped[str] = mapped_column(String(32), nullable=False, default="Intermediate")
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    priority_score: Mapped[float] = mapped_column(Float, nullable=False, default=0.5)
    priority_label: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    excerpt_preview: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, index=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=_utc_now,
        server_default=func.now(),
        onupdate=_utc_now,
    )
