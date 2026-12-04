"""Pydantic schemas for AI Tutor Q&A, status, response modes, and interaction summaries."""

from typing import Literal

from pydantic import BaseModel, Field, field_validator

from backend.schemas.conversation import ChatMessageResponse, MessageCitationResponse


class TutorModeOption(BaseModel):
    """Metadata describing an answer or pedagogical response mode."""

    key: str
    label: str
    description: str


class TutorModesResponse(BaseModel):
    """Available answer modes, pedagogical response modes, and difficulties."""

    answer_modes: list[TutorModeOption]
    response_modes: list[TutorModeOption]
    difficulties: list[str]


class TutorStatusResponse(BaseModel):
    """Health and readiness status of local Ollama inference and RAG embeddings."""

    ollama_available: bool
    model_configured: str
    model_available: bool
    embedding_model: str
    embedding_dimension: int
    indexed_documents_count: int
    indexed_chunks_count: int
    vector_index_sync_status: str
    status_message: str


class TutorAskRequest(BaseModel):
    """Request to ask the Personalized AI Tutor a question."""

    question: str = Field(..., min_length=2, max_length=2000)
    conversation_id: int | None = None
    answer_mode: Literal["study_material", "general_ai"] = "study_material"
    response_mode: Literal[
        "explain_concept",
        "simple_language",
        "step_by_step",
        "summarize_notes",
        "key_points",
        "exam_revision",
        "example_analogy",
        "practice_check",
    ] = "explain_concept"
    difficulty_override: Literal["Beginner", "Intermediate", "Advanced"] | None = None
    subject_id: int | None = None
    topic_id: int | None = None
    document_ids: list[int] | None = Field(default=None, max_length=20)
    top_k: int | None = Field(default=None, ge=1, le=10)

    @field_validator("question")
    @classmethod
    def _clean_question(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Question must contain at least 2 non-whitespace characters.")
        return cleaned


class TutorAskResponse(BaseModel):
    """Response returned by the AI Tutor including citations and fallback guidance."""

    conversation_id: int
    conversation_title: str
    user_message: ChatMessageResponse
    assistant_message: ChatMessageResponse
    citations: list[MessageCitationResponse] = Field(default_factory=list)
    answer_mode: str
    response_mode: str
    effective_difficulty: str
    generation_status: str
    insufficient_evidence: bool = False
    general_ai_disclaimer: str | None = None
    fallback_note: str | None = None
    retrieved_excerpts_count: int = 0
    retrieval_latency_ms: int = 0
    generation_latency_ms: int = 0


class LearningInteractionSummaryResponse(BaseModel):
    """Aggregated summary of a student's AI Tutor learning interactions."""

    total_interactions: int
    study_material_questions: int
    general_ai_questions: int
    helpful_feedback_count: int
    recent_topics: list[str]
    mode_breakdown: dict[str, int]
