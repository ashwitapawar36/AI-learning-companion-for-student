"""Pydantic schemas for extended learning profiles and performance analytics."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field

from backend.schemas.student import StudentProfileUpdate


class LearningProfileUpdate(StudentProfileUpdate):
    """Alias inheriting full validated profile and learning fields."""


class LearningProfileResponse(BaseModel):
    """Student learning profile enriched with completion percentage tracking."""

    student_id: int
    full_name: str
    email: str
    academic_level: str
    course_or_stream: str
    learning_preferences: dict[str, Any] = Field(default_factory=dict)
    bio: str | None = None
    preferred_learning_style: str
    preferred_explanation_difficulty: str
    daily_study_goal: int
    areas_of_interest: list[str] = Field(default_factory=list)
    subjects_studied: list[str] = Field(default_factory=list)
    learning_objectives: str | None = None
    preferred_learning_language: str
    self_assessed_knowledge_level: str
    difficult_subjects: list[str] = Field(default_factory=list)
    difficult_topics: list[str] = Field(default_factory=list)
    preferred_learning_pace: str
    academic_goals: str | None = None
    profile_completion_percentage: int
    missing_profile_fields: list[str] = Field(default_factory=list)
    updated_at: datetime


class SubjectPerformanceItem(BaseModel):
    """Aggregated student performance for a single assessed subject."""

    subject_id: int
    subject_name: str
    assessments_completed: int
    questions_attempted: int
    correct_answers: int
    accuracy_percentage: float
    average_score_percentage: float
    derived_knowledge_level: str


class TopicPerformanceItem(BaseModel):
    """Aggregated student performance for a single assessed topic."""

    topic_id: int
    topic_name: str
    subject_id: int
    subject_name: str
    questions_attempted: int
    correct_answers: int
    accuracy_percentage: float
    status: str  # Strong, Needs Revision, Weak
    evidence_strength: str


class DifficultyPerformanceItem(BaseModel):
    """Aggregated accuracy broken down by question difficulty."""

    difficulty_level: str
    questions_attempted: int
    correct_answers: int
    accuracy_percentage: float


class ScoreTrendPoint(BaseModel):
    """Single chronological point for assessment score trend visualization."""

    assessment_id: int
    submitted_at: datetime
    subject_name: str
    topic_name: str | None = None
    percentage: float
    derived_knowledge_level: str


class PerformanceOverviewResponse(BaseModel):
    """Complete student knowledge analysis distinguishing self-reported vs assessed performance."""

    has_assessments: bool
    total_assessments_completed: int
    total_questions_answered: int
    correct_answer_percentage: float | None = None
    incorrect_answer_percentage: float | None = None
    overall_average_score: float | None = None
    latest_assessment_score: float | None = None
    self_assessed_knowledge_level: str
    assessment_derived_knowledge_level: str | None = None
    evidence_status: str
    strong_topics: list[str] = Field(default_factory=list)
    weak_topics: list[str] = Field(default_factory=list)
    topics_requiring_revision: list[str] = Field(default_factory=list)
    unassessed_topics_count: int = 0
    score_trend: list[ScoreTrendPoint] = Field(default_factory=list)
    subject_performance: list[SubjectPerformanceItem] = Field(default_factory=list)
    topic_performance: list[TopicPerformanceItem] = Field(default_factory=list)
    difficulty_performance: list[DifficultyPerformanceItem] = Field(default_factory=list)
