"""Pydantic schemas for RAG-Generated Practice Questions and Adaptive Practice Sessions."""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class PracticeGenerateRequest(BaseModel):
    """Request to generate RAG-grounded candidate practice questions from owned notes."""

    subject_id: int
    topic_id: int
    document_ids: list[int] | None = None
    question_type: Literal["mcq", "true_false"] = "mcq"
    difficulty_level: Literal["Beginner", "Intermediate", "Advanced"] = "Intermediate"
    count: int = Field(default=3, ge=1, le=10)


class PracticeQuestionGeneratedResponse(BaseModel):
    """Validated candidate practice question clearly separated from validated bank."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    topic_id: int
    document_id: int | None = None
    question_type: str
    question_text: str
    options_json: dict[str, str] | None = None
    correct_answer: str
    hint: str | None = None
    explanation: str
    difficulty_level: str
    source_citation: str
    model_name: str
    validation_status: str
    created_at: datetime


class PracticeGenerateResponse(BaseModel):
    """Outcome of RAG practice question generation with bank fallback indication."""

    generated_questions: list[PracticeQuestionGeneratedResponse]
    used_bank_fallback: bool = False
    fallback_reason: str | None = None


class PracticeStartRequest(BaseModel):
    """Start an adaptive practice session mixing validated bank and/or RAG items."""

    subject_id: int
    topic_id: int | None = None
    difficulty_level: Literal["Beginner", "Intermediate", "Advanced"] | None = None
    question_count: int = Field(default=5, ge=1, le=20)
    include_generated: bool = True
    retry_session_id: int | None = None


class PracticeQuestionPublic(BaseModel):
    """Sanitized practice item returned before submission (never leaks correct_answer)."""

    slot_index: int
    source_kind: str
    question_type: str
    topic_name: str
    difficulty_level: str
    question_text: str
    options: dict[str, str] | None = None
    hint: str | None = None
    validation_status: str
    source_citation: str | None = None


class PracticeSessionResponse(BaseModel):
    """Active or completed practice session details."""

    session_id: int
    student_id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    difficulty_level: str
    recommended_difficulty_note: str | None = None
    requested_count: int
    actual_count: int
    status: str
    questions: list[PracticeQuestionPublic]
    started_at: datetime
    submitted_at: datetime | None = None


class PracticeAnswerItem(BaseModel):
    """Single submitted answer inside a practice session."""

    slot_index: int = Field(..., ge=0)
    student_answer: str | None = Field(default=None, max_length=2000)


class PracticeSubmitRequest(BaseModel):
    """Full submission payload for an adaptive practice session."""

    answers: list[PracticeAnswerItem]
    attempt_number: int = Field(default=1, ge=1, le=10)


class PracticeQuestionReview(BaseModel):
    """Evaluated practice item shown only after session submission."""

    slot_index: int
    source_kind: str
    question_type: str
    topic_name: str
    difficulty_level: str
    validation_status: str
    question_text: str
    options: dict[str, str] | None = None
    student_answer: str | None = None
    correct_answer: str
    is_correct: bool | None = None
    grading_mode: str
    explanation: str
    source_citation: str | None = None
    source_deleted: bool = False


class PracticeResultResponse(BaseModel):
    """Completed practice session result with adaptive next-difficulty guidance."""

    session_id: int
    student_id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    difficulty_level: str
    status: str
    total_questions: int
    correct_count: int
    score_percentage: float
    recommended_next_difficulty: str | None = None
    adaptation_reason: str | None = None
    submitted_at: datetime | None = None
    question_reviews: list[PracticeQuestionReview]


class PracticeHistoryItem(BaseModel):
    """Compact summary item for previous practice attempts."""

    session_id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    difficulty_level: str
    actual_count: int
    status: str
    score_percentage: float | None = None
    recommended_next_difficulty: str | None = None
    started_at: datetime
    submitted_at: datetime | None = None


class PracticeHistoryResponse(BaseModel):
    """List of previous adaptive practice sessions."""

    sessions: list[PracticeHistoryItem]
    total_count: int
