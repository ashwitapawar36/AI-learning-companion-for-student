"""Pydantic schemas for academic Subjects and Topics."""

from pydantic import BaseModel, Field


class SubjectSummaryResponse(BaseModel):
    """Public metadata for an available academic subject."""

    id: int
    name: str
    description: str
    academic_level: str
    is_demo: bool
    is_active: bool
    topic_count: int
    question_count: int


class TopicQuestionCounts(BaseModel):
    """Available question counts broken down by difficulty."""

    Beginner: int = 0
    Intermediate: int = 0
    Advanced: int = 0
    total: int = 0


class TopicResponse(BaseModel):
    """Public metadata for an academic topic within a subject."""

    id: int
    subject_id: int
    name: str
    description: str
    difficulty_level: str
    sequence_order: int
    prerequisite_topic_ids: list[int] = Field(default_factory=list)
    prerequisite_topic_names: list[str] = Field(default_factory=list)
    is_active: bool
    question_counts: TopicQuestionCounts


class SubjectTopicsResponse(BaseModel):
    """Subject details together with its ordered active topics."""

    subject: SubjectSummaryResponse
    topics: list[TopicResponse]
