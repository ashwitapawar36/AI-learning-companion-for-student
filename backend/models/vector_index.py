"""SQLAlchemy ORM model tracking per-student FAISS vector index metadata."""

from datetime import datetime, timezone

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from backend.database import Base


def _utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class VectorIndexMetadata(Base):
    """Tracks FAISS index version, embedding config, and synchronization state per student."""

    __tablename__ = "vector_index_metadata"
    __table_args__ = (
        CheckConstraint(
            "sync_status IN ('ready', 'rebuilding', 'stale', 'error')",
            name="ck_vector_index_metadata_sync_status",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    student_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("students.id", ondelete="CASCADE"),
        unique=True,
        index=True,
        nullable=False,
    )
    embedding_model: Mapped[str] = mapped_column(String(120), nullable=False)
    embedding_dimension: Mapped[int] = mapped_column(Integer, nullable=False, default=384)
    vector_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    index_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    sync_status: Mapped[str] = mapped_column(String(32), nullable=False, default="ready")
    last_error: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_rebuilt_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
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
