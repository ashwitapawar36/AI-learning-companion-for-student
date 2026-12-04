"""Pydantic schemas for assessment start, submission, review, and history."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AssessmentStartRequest(BaseModel):
    """Request payload to start a diagnostic assessment session."""

    subject_id: int = Field(gt=0)
    topic_id: int | None = Field(default=None, gt=0)
    difficulty_level: Literal["Beginner", "Intermediate", "Advanced", "Mixed"] = "Beginner"
    question_count: int = Field(default=5, ge=1, le=20)


class AssessmentQuestionPublic(BaseModel):
    """Question payload sent before submission (never includes correct answer or explanation)."""

    id: int
    subject_id: int
    topic_id: int
    topic_name: str
    difficulty_level: str
    marks: int
    question_text: str
    options: dict[str, str]


class AssessmentSessionDetailResponse(BaseModel):
    """Active or completed assessment session details without leaking answer keys."""

    assessment_id: int
    student_id: int
    subject_id: int
    subject_name: str
    topic_id: int | None = None
    topic_name: str | None = None
    difficulty_level: str
    requested_question_count: int
    actual_question_count: int
    status: str
    notice: str | None = None
    started_at: datetime
    submitted_at: datetime | None = None
    questions: list[AssessmentQuestionPublic]


class AssessmentAnswerItem(BaseModel):
    """Single answer submitted by a student (selected_option may be None if unanswered)."""

    question_id: int = Field(gt=0)
    selected_option: Literal["A", "B", "C", "D"] | None = None


class AssessmentSubmitRequest(BaseModel):
    """Submission payload containing student answers for evaluation."""

    answers: list[AssessmentAnswerItem] = Field(default_factory=list)


class AssessmentQuestionReview(BaseModel):
    """Post-submission per-question grading breakdown using preserved snapshots."""

    question_id: int
    topic_name: str
    difficulty_level: str
    question_text: str
    options: dict[str, str]
    selected_option: str | None = None
    correct_option: str
    is_correct: bool
    marks_awarded: int
    marks_possible: int
    explanation: str


class AssessmentResultResponse(BaseModel):
    """Evaluated assessment summary and question-by-question review."""

    assessment_id: int
    student_id: int
    subject_id: int
    subject_name: str
    topic_id: int | None = None
    topic_name: str | None = None
    difficulty_level: str
    status: str
    total_questions: int
    answered_questions: int
    unanswered_questions: int
    correct_count: int
    incorrect_count: int
    earned_marks: int
    total_marks: int
    percentage: float
    derived_knowledge_level: str
    evidence_strength: str
    feedback_summary: str
    feedback_source: str = "deterministic"
    submitted_at: datetime
    question_reviews: list[AssessmentQuestionReview] = Field(default_factory=list)


class AssessmentHistoryItem(BaseModel):
    """Concise assessment history record for a student."""

    assessment_id: int
    subject_id: int
    subject_name: str
    topic_id: int | None = None
    topic_name: str | None = None
    difficulty_level: str
    status: str
    total_questions: int
    correct_count: int | None = None
    earned_marks: int | None = None
    total_marks: int | None = None
    percentage: float | None = None
    derived_knowledge_level: str | None = None
    started_at: datetime
    submitted_at: datetime | None = None
