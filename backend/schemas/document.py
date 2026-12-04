"""Pydantic schemas for student study material documents and ingestion status."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

ALLOWED_FILE_TYPES = ("pdf", "txt", "docx")
ALLOWED_DOCUMENT_STATUSES = ("Uploaded", "Processing", "Indexed", "Failed")


class DocumentChunkPreview(BaseModel):
    """Sanitized preview of a single indexed document chunk."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    chunk_index: int
    chunk_text: str
    page_number: int | None = None
    page_range: str | None = None
    section_heading: str | None = None
    token_count: int


class DocumentResponse(BaseModel):
    """Public metadata for an uploaded study material (never exposes disk paths)."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    title: str
    original_filename: str
    file_type: str
    file_size_bytes: int
    status: str
    page_count: int | None = None
    chunk_count: int
    error_message: str | None = None
    created_at: datetime
    updated_at: datetime


class DocumentDetailResponse(DocumentResponse):
    """Document metadata accompanied by a sample of extracted chunks."""

    preview_chunks: list[DocumentChunkPreview] = Field(default_factory=list)


class DocumentStatusResponse(BaseModel):
    """Lightweight processing status response for polling."""

    document_id: int
    title: str
    status: str
    page_count: int | None = None
    chunk_count: int
    error_message: str | None = None
    updated_at: datetime


class DocumentPreviewResponse(BaseModel):
    """Document chunk preview payload."""

    document_id: int
    title: str
    status: str
    total_chunks: int
    chunks: list[DocumentChunkPreview] = Field(default_factory=list)


class DocumentListResponse(BaseModel):
    """Paginated/filtered list of a student's study materials."""

    documents: list[DocumentResponse]
    total_count: int


class DocumentDeleteResponse(BaseModel):
    """Confirmation payload after deleting a document and scrubbing its vectors."""

    message: str
    document_id: int
    removed_vectors: int
    redacted_citations: int
    warning: str
