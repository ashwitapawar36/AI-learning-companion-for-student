"""Pydantic schemas for AI Tutor conversations, messages, citations, and feedback."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ALLOWED_ANSWER_MODES = ("study_material", "general_ai")
ALLOWED_RESPONSE_MODES = (
    "explain_concept",
    "simple_language",
    "step_by_step",
    "summarize_notes",
    "key_points",
    "exam_revision",
    "example_analogy",
    "practice_check",
)
ALLOWED_TUTOR_DIFFICULTIES = ("Beginner", "Intermediate", "Advanced")
ALLOWED_FEEDBACK_TYPES = (
    "helpful",
    "not_helpful",
    "too_difficult",
    "too_simple",
    "still_confused",
)


class MessageCitationResponse(BaseModel):
    """Validated source citation attached to an assistant message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    document_id: int | None = None
    chunk_id: int | None = None
    citation_label: str
    document_title: str
    page_number: int | None = None
    page_range: str | None = None
    section_heading: str | None = None
    excerpt: str
    similarity_score: float
    source_deleted: bool


class ChatMessageResponse(BaseModel):
    """Individual user or assistant turn in a tutor conversation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    conversation_id: int
    role: str
    content: str
    answer_mode: str
    response_mode: str
    difficulty_level: str
    generation_status: str
    model_name: str | None = None
    latency_ms: int | None = None
    citations: list[MessageCitationResponse] = Field(default_factory=list)
    created_at: datetime


class ConversationCreateRequest(BaseModel):
    """Request to create a new persistent AI Tutor conversation."""

    title: str | None = Field(default=None, max_length=200)
    subject_id: int | None = None
    topic_id: int | None = None
    document_id: int | None = None
    default_answer_mode: Literal["study_material", "general_ai"] = "study_material"
    default_response_mode: Literal[
        "explain_concept",
        "simple_language",
        "step_by_step",
        "summarize_notes",
        "key_points",
        "exam_revision",
        "example_analogy",
        "practice_check",
    ] = "explain_concept"
    default_difficulty: Literal["Beginner", "Intermediate", "Advanced"] = "Intermediate"

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class ConversationUpdateRequest(BaseModel):
    """Request to rename or update default scope/mode for an existing conversation."""

    title: str | None = Field(default=None, min_length=1, max_length=200)
    subject_id: int | None = None
    topic_id: int | None = None
    document_id: int | None = None
    default_answer_mode: Literal["study_material", "general_ai"] | None = None
    default_response_mode: (
        Literal[
            "explain_concept",
            "simple_language",
            "step_by_step",
            "summarize_notes",
            "key_points",
            "exam_revision",
            "example_analogy",
            "practice_check",
        ]
        | None
    ) = None
    default_difficulty: Literal["Beginner", "Intermediate", "Advanced"] | None = None

    @field_validator("title")
    @classmethod
    def _clean_title(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Conversation title cannot be empty.")
        return cleaned


class ConversationSummaryResponse(BaseModel):
    """Summary metadata for listing a student's conversations."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    subject_id: int | None = None
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    document_id: int | None = None
    title: str
    default_answer_mode: str
    default_response_mode: str
    default_difficulty: str
    message_count: int = 0
    last_message_preview: str | None = None
    created_at: datetime
    updated_at: datetime


class ConversationDetailResponse(ConversationSummaryResponse):
    """Conversation metadata with ordered message turns and citations."""

    messages: list[ChatMessageResponse] = Field(default_factory=list)


class ConversationListResponse(BaseModel):
    """List of conversations owned by the authenticated student."""

    conversations: list[ConversationSummaryResponse]
    total_count: int


class TutorFeedbackCreateRequest(BaseModel):
    """Explicit student feedback submitted for an assistant message."""

    feedback_type: Literal[
        "helpful",
        "not_helpful",
        "too_difficult",
        "too_simple",
        "still_confused",
    ]
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def _clean_comment(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class TutorFeedbackResponse(BaseModel):
    """Stored feedback confirmation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    conversation_id: int
    message_id: int
    feedback_type: str
    comment: str | None = None
    created_at: datetime
