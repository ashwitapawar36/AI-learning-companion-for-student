"""Pydantic request and response schemas package."""

from backend.schemas.assessment import (
    AssessmentAnswerItem,
    AssessmentHistoryItem,
    AssessmentQuestionPublic,
    AssessmentQuestionReview,
    AssessmentResultResponse,
    AssessmentSessionDetailResponse,
    AssessmentStartRequest,
    AssessmentSubmitRequest,
)
from backend.schemas.auth import (
    LogoutResponse,
    StudentLoginRequest,
    StudentRegisterRequest,
    TokenResponse,
)
from backend.schemas.learning import (
    DifficultyPerformanceItem,
    LearningProfileResponse,
    LearningProfileUpdate,
    PerformanceOverviewResponse,
    ScoreTrendPoint,
    SubjectPerformanceItem,
    TopicPerformanceItem,
)
from backend.schemas.recommendation import (
    RecommendationItemResponse,
    RecommendationsResponse,
)
from backend.schemas.student import (
    ALLOWED_DIFFICULTIES,
    ALLOWED_LEARNING_PACES,
    ALLOWED_LEARNING_STYLES,
    ALLOWED_SELF_KNOWLEDGE_LEVELS,
    StudentProfileResponse,
    StudentProfileUpdate,
    StudentResponse,
)
from backend.schemas.subject import (
    SubjectSummaryResponse,
    SubjectTopicsResponse,
    TopicQuestionCounts,
    TopicResponse,
)

__all__ = [
    "ALLOWED_DIFFICULTIES",
    "ALLOWED_LEARNING_PACES",
    "ALLOWED_LEARNING_STYLES",
    "ALLOWED_SELF_KNOWLEDGE_LEVELS",
    "AssessmentAnswerItem",
    "AssessmentHistoryItem",
    "AssessmentQuestionPublic",
    "AssessmentQuestionReview",
    "AssessmentResultResponse",
    "AssessmentSessionDetailResponse",
    "AssessmentStartRequest",
    "AssessmentSubmitRequest",
    "DifficultyPerformanceItem",
    "LearningProfileResponse",
    "LearningProfileUpdate",
    "LogoutResponse",
    "PerformanceOverviewResponse",
    "RecommendationItemResponse",
    "RecommendationsResponse",
    "ScoreTrendPoint",
    "StudentLoginRequest",
    "StudentProfileResponse",
    "StudentProfileUpdate",
    "StudentRegisterRequest",
    "StudentResponse",
    "SubjectPerformanceItem",
    "SubjectSummaryResponse",
    "SubjectTopicsResponse",
    "TokenResponse",
    "TopicPerformanceItem",
    "TopicQuestionCounts",
    "TopicResponse",
]
