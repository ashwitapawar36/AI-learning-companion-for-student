"""Pydantic schemas for personalized rule-based learning recommendations."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class RecommendationItemResponse(BaseModel):
    """Single persisted personalized learning recommendation."""

    id: int
    category: str
    title: str
    description: str
    reason: str
    subject_id: int | None = None
    topic_id: int | None = None
    subject_name: str | None = None
    topic_name: str | None = None
    priority_level: str
    suggested_difficulty: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class RecommendationsResponse(BaseModel):
    """Adaptive learning summary and active personalized recommendations."""

    student_id: int
    self_assessed_knowledge_level: str
    assessment_derived_knowledge_level: str | None = None
    recommended_difficulty: str
    recommended_daily_study_minutes: int
    evidence_status: str
    adaptive_summary: str
    next_suggested_activity: str
    recommendations: list[RecommendationItemResponse] = Field(default_factory=list)
