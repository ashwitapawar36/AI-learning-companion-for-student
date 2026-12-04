"""Phase 3 tables for documents, chunks, vector index metadata, conversations, citations, and feedback.

Revision ID: 0002_phase3
Revises: 0001_phase2
Create Date: 2026-12-04 14:38:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_phase3"
down_revision: str | Sequence[str] | None = "0001_phase2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create Phase 3 RAG and AI Tutor tables safely without altering Phase 0-2 records."""
    bind = op.get_bind()
    tables = set(sa.inspect(bind).get_table_names())

    if "documents" not in tables:
        op.create_table(
            "documents",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("original_filename", sa.String(length=255), nullable=False),
            sa.Column("storage_filename", sa.String(length=120), nullable=False),
            sa.Column("file_type", sa.String(length=16), nullable=False),
            sa.Column("file_size_bytes", sa.Integer(), nullable=False),
            sa.Column("file_hash", sa.String(length=64), nullable=False),
            sa.Column("status", sa.String(length=32), nullable=False, server_default="Uploaded"),
            sa.Column("page_count", sa.Integer(), nullable=True),
            sa.Column("chunk_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("error_message", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint("file_type IN ('pdf', 'txt', 'docx')", name="ck_documents_file_type"),
            sa.CheckConstraint("file_size_bytes > 0", name="ck_documents_positive_size"),
            sa.CheckConstraint("status IN ('Uploaded', 'Processing', 'Indexed', 'Failed')", name="ck_documents_status"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("storage_filename"),
            sa.UniqueConstraint("student_id", "file_hash", name="uq_documents_student_file_hash"),
        )
        op.create_index("ix_documents_student_id", "documents", ["student_id"], unique=False)
        op.create_index("ix_documents_subject_id", "documents", ["subject_id"], unique=False)
        op.create_index("ix_documents_topic_id", "documents", ["topic_id"], unique=False)
        op.create_index("ix_documents_file_hash", "documents", ["file_hash"], unique=False)
        op.create_index("ix_documents_status", "documents", ["status"], unique=False)

    if "document_chunks" not in tables:
        op.create_table(
            "document_chunks",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("document_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=False),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("chunk_index", sa.Integer(), nullable=False),
            sa.Column("chunk_text", sa.Text(), nullable=False),
            sa.Column("page_number", sa.Integer(), nullable=True),
            sa.Column("page_range", sa.String(length=40), nullable=True),
            sa.Column("section_heading", sa.String(length=255), nullable=True),
            sa.Column("token_count", sa.Integer(), nullable=False),
            sa.Column("embedding_model", sa.String(length=120), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="RESTRICT"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
            sa.UniqueConstraint("document_id", "chunk_index", name="uq_document_chunks_doc_idx"),
        )
        op.create_index("ix_document_chunks_document_id", "document_chunks", ["document_id"], unique=False)
        op.create_index("ix_document_chunks_student_id", "document_chunks", ["student_id"], unique=False)
        op.create_index("ix_document_chunks_subject_id", "document_chunks", ["subject_id"], unique=False)
        op.create_index("ix_document_chunks_topic_id", "document_chunks", ["topic_id"], unique=False)

    if "vector_index_metadata" not in tables:
        op.create_table(
            "vector_index_metadata",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("embedding_model", sa.String(length=120), nullable=False),
            sa.Column("embedding_dimension", sa.Integer(), nullable=False, server_default="384"),
            sa.Column("vector_count", sa.Integer(), nullable=False, server_default="0"),
            sa.Column("index_version", sa.Integer(), nullable=False, server_default="1"),
            sa.Column("sync_status", sa.String(length=32), nullable=False, server_default="ready"),
            sa.Column("last_error", sa.Text(), nullable=True),
            sa.Column("last_rebuilt_at", sa.DateTime(timezone=True), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint("sync_status IN ('ready', 'rebuilding', 'stale', 'error')", name="ck_vector_index_metadata_sync_status"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_vector_index_metadata_student_id", "vector_index_metadata", ["student_id"], unique=True)

    if "chat_conversations" not in tables:
        op.create_table(
            "chat_conversations",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=True),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("document_id", sa.Integer(), nullable=True),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("default_answer_mode", sa.String(length=32), nullable=False, server_default="study_material"),
            sa.Column("default_response_mode", sa.String(length=64), nullable=False, server_default="explain_concept"),
            sa.Column("default_difficulty", sa.String(length=32), nullable=False, server_default="Intermediate"),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint("default_answer_mode IN ('study_material', 'general_ai')", name="ck_chat_conversations_answer_mode"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_chat_conversations_student_id", "chat_conversations", ["student_id"], unique=False)
        op.create_index("ix_chat_conversations_subject_id", "chat_conversations", ["subject_id"], unique=False)
        op.create_index("ix_chat_conversations_topic_id", "chat_conversations", ["topic_id"], unique=False)
        op.create_index("ix_chat_conversations_document_id", "chat_conversations", ["document_id"], unique=False)

    if "chat_messages" not in tables:
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("conversation_id", sa.Integer(), nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("role", sa.String(length=16), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("answer_mode", sa.String(length=32), nullable=False, server_default="study_material"),
            sa.Column("response_mode", sa.String(length=64), nullable=False, server_default="explain_concept"),
            sa.Column("difficulty_level", sa.String(length=32), nullable=False, server_default="Intermediate"),
            sa.Column("generation_status", sa.String(length=32), nullable=False, server_default="completed"),
            sa.Column("model_name", sa.String(length=80), nullable=True),
            sa.Column("latency_ms", sa.Integer(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint("role IN ('user', 'assistant')", name="ck_chat_messages_role"),
            sa.CheckConstraint(
                "generation_status IN ('completed', 'insufficient_evidence', 'ollama_unavailable', 'timeout', 'error')",
                name="ck_chat_messages_generation_status",
            ),
            sa.ForeignKeyConstraint(["conversation_id"], ["chat_conversations.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_chat_messages_conversation_id", "chat_messages", ["conversation_id"], unique=False)
        op.create_index("ix_chat_messages_student_id", "chat_messages", ["student_id"], unique=False)

    if "message_citations" not in tables:
        op.create_table(
            "message_citations",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("message_id", sa.Integer(), nullable=False),
            sa.Column("document_id", sa.Integer(), nullable=True),
            sa.Column("chunk_id", sa.Integer(), nullable=True),
            sa.Column("citation_label", sa.String(length=16), nullable=False),
            sa.Column("document_title", sa.String(length=200), nullable=False),
            sa.Column("page_number", sa.Integer(), nullable=True),
            sa.Column("page_range", sa.String(length=40), nullable=True),
            sa.Column("section_heading", sa.String(length=255), nullable=True),
            sa.Column("excerpt", sa.Text(), nullable=False),
            sa.Column("similarity_score", sa.Float(), nullable=False),
            sa.Column("source_deleted", sa.Boolean(), nullable=False, server_default=sa.false()),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["message_id"], ["chat_messages.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["chunk_id"], ["document_chunks.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_message_citations_message_id", "message_citations", ["message_id"], unique=False)
        op.create_index("ix_message_citations_document_id", "message_citations", ["document_id"], unique=False)
        op.create_index("ix_message_citations_chunk_id", "message_citations", ["chunk_id"], unique=False)

    if "tutor_feedback" not in tables:
        op.create_table(
            "tutor_feedback",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("conversation_id", sa.Integer(), nullable=False),
            sa.Column("message_id", sa.Integer(), nullable=False),
            sa.Column("feedback_type", sa.String(length=32), nullable=False),
            sa.Column("comment", sa.Text(), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.CheckConstraint(
                "feedback_type IN ('helpful', 'not_helpful', 'too_difficult', 'too_simple', 'still_confused')",
                name="ck_tutor_feedback_type",
            ),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["conversation_id"], ["chat_conversations.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["message_id"], ["chat_messages.id"], ondelete="CASCADE"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_tutor_feedback_student_id", "tutor_feedback", ["student_id"], unique=False)
        op.create_index("ix_tutor_feedback_conversation_id", "tutor_feedback", ["conversation_id"], unique=False)
        op.create_index("ix_tutor_feedback_message_id", "tutor_feedback", ["message_id"], unique=False)

    if "learning_interactions" not in tables:
        op.create_table(
            "learning_interactions",
            sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
            sa.Column("student_id", sa.Integer(), nullable=False),
            sa.Column("subject_id", sa.Integer(), nullable=True),
            sa.Column("topic_id", sa.Integer(), nullable=True),
            sa.Column("conversation_id", sa.Integer(), nullable=True),
            sa.Column("interaction_type", sa.String(length=48), nullable=False),
            sa.Column("answer_mode", sa.String(length=32), nullable=False, server_default="study_material"),
            sa.Column("response_mode", sa.String(length=64), nullable=False, server_default="explain_concept"),
            sa.Column("difficulty_used", sa.String(length=32), nullable=False, server_default="Intermediate"),
            sa.Column("topic_label", sa.String(length=150), nullable=True),
            sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
            sa.ForeignKeyConstraint(["student_id"], ["students.id"], ondelete="CASCADE"),
            sa.ForeignKeyConstraint(["subject_id"], ["subjects.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["topic_id"], ["topics.id"], ondelete="SET NULL"),
            sa.ForeignKeyConstraint(["conversation_id"], ["chat_conversations.id"], ondelete="SET NULL"),
            sa.PrimaryKeyConstraint("id"),
        )
        op.create_index("ix_learning_interactions_student_id", "learning_interactions", ["student_id"], unique=False)
        op.create_index("ix_learning_interactions_subject_id", "learning_interactions", ["subject_id"], unique=False)
        op.create_index("ix_learning_interactions_topic_id", "learning_interactions", ["topic_id"], unique=False)
        op.create_index("ix_learning_interactions_conversation_id", "learning_interactions", ["conversation_id"], unique=False)
        op.create_index("ix_learning_interactions_interaction_type", "learning_interactions", ["interaction_type"], unique=False)


def downgrade() -> None:
    """Drop Phase 3 tables only."""
    for table_name in (
        "learning_interactions",
        "tutor_feedback",
        "message_citations",
        "chat_messages",
        "chat_conversations",
        "vector_index_metadata",
        "document_chunks",
        "documents",
    ):
        op.drop_table(table_name)
