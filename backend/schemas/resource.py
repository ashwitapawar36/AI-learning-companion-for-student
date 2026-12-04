"""Pydantic schemas for Learning Resources, Saved State, and Semantic Recommendations."""

from datetime import datetime
from typing import Literal
from urllib.parse import urlparse

from pydantic import BaseModel, ConfigDict, Field, field_validator


class LearningResourceCreateRequest(BaseModel):
    """Student-supplied or custom external resource creation with strict URL scheme guard."""

    subject_id: int
    topic_id: int | None = None
    title: str = Field(..., min_length=2, max_length=220)
    description: str = Field(..., min_length=4, max_length=2000)
    resource_type: Literal[
        "study_guide",
        "topic_summary",
        "official_docs",
        "article",
        "video",
        "practice_exercise",
    ] = "article"
    difficulty_level: Literal["Beginner", "Intermediate", "Advanced"] = "Intermediate"
    estimated_minutes: int = Field(default=20, ge=5, le=240)
    source_url: str | None = Field(default=None, max_length=500)

    @field_validator("source_url")
    @classmethod
    def _validate_safe_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        cleaned = value.strip()
        parsed = urlparse(cleaned)
        if parsed.scheme.lower() not in ("http", "https") or not parsed.netloc:
            raise ValueError("External resource URLs must start with http:// or https:// and include a valid host.")
        return cleaned


class LearningResourceResponse(BaseModel):
    """Public resource view merging library metadata and current student's bookmark/completion."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    subject_id: int
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    document_id: int | None = None
    conversation_id: int | None = None
    created_by_student_id: int | None = None
    title: str
    description: str
    resource_type: str
    difficulty_level: str
    estimated_minutes: int
    source_type: str
    source_url: str | None = None
    content_excerpt: str | None = None
    verification_status: str
    verified_at: datetime | None = None
    is_active: bool
    is_saved: bool = False
    is_completed: bool = False
    completed_at: datetime | None = None
    created_at: datetime


class LearningResourceListResponse(BaseModel):
    """Filtered resource list."""

    resources: list[LearningResourceResponse]
    total_count: int


class ResourceRecommendationResponse(BaseModel):
    """Personalized learning resource recommendation with transparent reasoning."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    resource_id: int | None = None
    subject_id: int | None = None
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    document_id: int | None = None
    title: str
    reason: str
    difficulty_level: str
    estimated_minutes: int
    priority_score: float
    priority_label: str
    source_type: str | None = None
    verification_status: str | None = None
    source_url: str | None = None
    excerpt_preview: str | None = None


class ResourceRecommendationsListResponse(BaseModel):
    """Student's personalized resource recommendations."""

    recommendations: list[ResourceRecommendationResponse]
    total_count: int


class SavedResourceActionResponse(BaseModel):
    """Status returned after saving, unsaving, or completing a resource."""

    resource_id: int
    is_saved: bool
    is_completed: bool
    message: str
