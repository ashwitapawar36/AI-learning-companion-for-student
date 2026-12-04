"""Pydantic schemas for the Phase 5 Intelligent AI Mentor, Learning State, Check-Ins, and Path."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ALLOWED_CHECKIN_MOODS = (
    "confident",
    "confused",
    "overwhelmed",
    "frustrated",
    "tired",
    "motivated",
)

ALLOWED_TEACHING_STRATEGIES = (
    "auto",
    "foundational_step_by_step",
    "simpler_alternative_examples",
    "guided_practice_reinforcement",
    "deep_challenge_problem_solving",
    "prerequisite_recovery",
    "exam_focused_revision",
    "light_manageable_session",
)


class StudentCheckInCreateRequest(BaseModel):
    """Optional, private student check-in payload."""

    mood_state: Literal["confident", "confused", "overwhelmed", "frustrated", "tired", "motivated"]
    subject_id: int | None = Field(default=None, gt=0)
    topic_id: int | None = Field(default=None, gt=0)
    needs_simpler_explanation: bool = False
    needs_more_practice: bool = False
    energy_level: int | None = Field(default=None, ge=1, le=5)
    notes: str | None = Field(default=None, max_length=1000)


class StudentCheckInResponse(BaseModel):
    """Persisted student check-in entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    subject_id: int | None = None
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    mood_state: str
    needs_simpler_explanation: bool
    needs_more_practice: bool
    energy_level: int | None = None
    notes: str | None = None
    created_at: datetime


class TeachingStrategyOverrideRequest(BaseModel):
    """Allows the student to override or restore automatic teaching strategy selection."""

    strategy_key: Literal[
        "auto",
        "foundational_step_by_step",
        "simpler_alternative_examples",
        "guided_practice_reinforcement",
        "deep_challenge_problem_solving",
        "prerequisite_recovery",
        "exam_focused_revision",
        "light_manageable_session",
    ]


class AdaptiveTeachingStrategyResponse(BaseModel):
    """Explainable adaptive teaching strategy integrated with the AI Tutor."""

    strategy_key: str
    strategy_title: str
    is_overridden: bool
    override_key: str | None = None
    recommended_response_mode: str
    recommended_response_mode_label: str
    recommended_difficulty: str
    recommended_session_minutes: int
    rationale: list[str]
    pedagogical_tactics: list[str]


class TopicDifficultyIndicatorResponse(BaseModel):
    """Deterministic early learning difficulty indicator per topic."""

    topic_id: int
    topic_name: str
    subject_id: int
    subject_name: str
    indicator_level: Literal[
        "Insufficient evidence",
        "On track",
        "Needs attention",
        "Needs additional support",
    ]
    is_unassessed: bool
    evidence_strength: str
    assessment_accuracy: float | None = None
    practice_accuracy: float | None = None
    confusion_signals: int
    missed_activities_count: int
    reasons: list[str]
    recommended_actions: list[str]


class TopicLearningStateResponse(BaseModel):
    """Consolidated per-topic academic & behavioral learning state."""

    topic_id: int
    topic_name: str
    subject_id: int
    subject_name: str
    assessed_knowledge_level: str | None = None
    assessment_accuracy: float | None = None
    recent_assessment_trend: str
    practice_accuracy: float | None = None
    practice_trend: str
    frequently_incorrect_concepts: list[str]
    prerequisite_gaps: list[str]
    is_unassessed: bool
    evidence_strength: str
    confusion_signals: int
    revision_status: str
    next_review_date: str | None = None
    study_consistency_percent: float
    aligned_goals: list[str]
    difficulty_indicator: TopicDifficultyIndicatorResponse
    recommended_next_activity: str
    target_page: str


class MentorRecommendationResponse(BaseModel):
    """Actionable mentor recommendation with evidence and navigation target."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    action_type: str
    title: str
    subject_id: int | None = None
    subject_name: str | None = None
    topic_id: int | None = None
    topic_name: str | None = None
    priority: str
    reason: str
    evidence_summary: str
    suggested_next_step: str
    target_page: str
    status: str


class MentorRecommendationUpdateRequest(BaseModel):
    """Update recommendation status (dismissed or completed)."""

    status: Literal["dismissed", "completed"]


class LearningPathNodeResponse(BaseModel):
    """Single node inside the prerequisite-ordered personalized learning path."""

    order_index: int
    subject_id: int
    subject_name: str
    topic_id: int
    topic_name: str
    node_status: Literal["Proficient", "Needs Support", "In Progress", "Unassessed"]
    indicator_level: str
    prerequisite_topic_names: list[str]
    suggested_practice_difficulty: str
    revision_status: str
    suggested_resources: list[str]
    uploaded_materials_count: int
    recommended_action: str
    target_page: str


class PersonalizedLearningPathResponse(BaseModel):
    """Complete prerequisite-ordered roadmap grounded in the existing 5-subject curriculum."""

    current_position_label: str
    completed_or_proficient_count: int
    attention_needed_count: int
    unassessed_count: int
    total_topics: int
    nodes: list[LearningPathNodeResponse]


class MentorAnalyticsBreakdown(BaseModel):
    """Real persisted advanced learning analytics metrics without fabricated claims."""

    practice_trend: list[dict]
    planned_vs_completed_weekly: dict[str, int]
    study_consistency_days_last_7: int
    active_goals_count: int
    completed_goals_count: int
    average_goal_progress_percent: float
    revision_completed_count: int
    revision_due_or_overdue_count: int
    difficulty_indicator_counts: dict[str, int]
    recent_learning_events: list[dict]


class MentorSummaryResponse(BaseModel):
    """Optional Ollama or deterministic coaching summary narrative."""

    summary_text: str
    source: Literal["ollama", "deterministic"]
    model_name: str | None = None
    generated_at: datetime


class MentorOverviewResponse(BaseModel):
    """Consolidated AI Mentor payload powering dashboard & dedicated AI Mentor page."""

    student_name: str
    has_learning_history: bool
    overall_status_label: str
    heuristic_disclaimer: str
    active_checkin: StudentCheckInResponse | None = None
    teaching_strategy: AdaptiveTeachingStrategyResponse
    top_recommendations: list[MentorRecommendationResponse]
    topics_needing_attention: list[TopicDifficultyIndicatorResponse]
    all_difficulty_indicators: list[TopicDifficultyIndicatorResponse]
    topic_states: list[TopicLearningStateResponse]
    learning_path: PersonalizedLearningPathResponse
    analytics: MentorAnalyticsBreakdown
    progress_feedback: list[str]
