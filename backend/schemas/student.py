"""Pydantic schemas for student accounts and learning profiles."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

ALLOWED_LEARNING_STYLES = {
    "visual": "Visual",
    "step-by-step": "Step-by-Step",
    "example-driven": "Example-Driven",
    "conceptual": "Conceptual",
    "practice-first": "Practice-First",
}

ALLOWED_DIFFICULTIES = {
    "beginner": "beginner",
    "intermediate": "intermediate",
    "advanced": "advanced",
}

ALLOWED_SELF_KNOWLEDGE_LEVELS = {
    "beginner": "Beginner",
    "intermediate": "Intermediate",
    "proficient": "Proficient",
    "advanced": "Advanced",
}

ALLOWED_LEARNING_PACES = {
    "slow": "slow",
    "moderate": "moderate",
    "fast": "fast",
}


def _normalize_learning_style(value: str) -> str:
    cleaned = value.strip()
    canonical = ALLOWED_LEARNING_STYLES.get(cleaned.lower())
    if canonical is None:
        valid = ", ".join(ALLOWED_LEARNING_STYLES.values())
        raise ValueError(f"preferred_learning_style must be one of: {valid}")
    return canonical


def _normalize_difficulty(value: str) -> str:
    cleaned = value.strip()
    canonical = ALLOWED_DIFFICULTIES.get(cleaned.lower())
    if canonical is None:
        valid = ", ".join(ALLOWED_DIFFICULTIES.values())
        raise ValueError(f"preferred_explanation_difficulty must be one of: {valid}")
    return canonical


def _clean_interests(values: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in values:
        text = item.strip()
        if text and text.lower() not in seen:
            seen.add(text.lower())
            cleaned.append(text[:80])
    return cleaned


def _clean_string_list(values: list[str]) -> list[str]:
    seen: set[str] = set()
    cleaned: list[str] = []
    for item in values:
        text = item.strip()
        if text and text.lower() not in seen:
            seen.add(text.lower())
            cleaned.append(text[:100])
    return cleaned


def _normalize_self_knowledge(value: str) -> str:
    cleaned = value.strip()
    canonical = ALLOWED_SELF_KNOWLEDGE_LEVELS.get(cleaned.lower())
    if canonical is None:
        valid = ", ".join(ALLOWED_SELF_KNOWLEDGE_LEVELS.values())
        raise ValueError(f"self_assessed_knowledge_level must be one of: {valid}")
    return canonical


def _normalize_learning_pace(value: str) -> str:
    cleaned = value.strip()
    canonical = ALLOWED_LEARNING_PACES.get(cleaned.lower())
    if canonical is None:
        valid = ", ".join(ALLOWED_LEARNING_PACES.values())
        raise ValueError(f"preferred_learning_pace must be one of: {valid}")
    return canonical


class StudentProfileResponse(BaseModel):
    """Public representation of a student's learning profile."""

    id: int
    student_id: int
    bio: str | None = None
    preferred_learning_style: str
    preferred_explanation_difficulty: str
    daily_study_goal: int
    areas_of_interest: list[str] = Field(default_factory=list)
    subjects_studied: list[str] = Field(default_factory=list)
    learning_objectives: str | None = None
    preferred_learning_language: str = "English"
    self_assessed_knowledge_level: str = "Beginner"
    difficult_subjects: list[str] = Field(default_factory=list)
    difficult_topics: list[str] = Field(default_factory=list)
    preferred_learning_pace: str = "moderate"
    academic_goals: str | None = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class StudentProfileUpdate(BaseModel):
    """Validated payload for updating personal details and learning profile settings."""

    full_name: str | None = Field(default=None, min_length=2, max_length=150)
    academic_level: str | None = Field(default=None, min_length=2, max_length=80)
    course_or_stream: str | None = Field(default=None, max_length=120)
    learning_preferences: dict[str, Any] | None = None
    bio: str | None = Field(default=None, max_length=1000)
    preferred_learning_style: str | None = None
    preferred_explanation_difficulty: str | None = None
    daily_study_goal: int | None = Field(default=None, ge=10, le=720)
    areas_of_interest: list[str] | None = None
    subjects_studied: list[str] | None = None
    learning_objectives: str | None = Field(default=None, max_length=1500)
    preferred_learning_language: str | None = Field(default=None, min_length=2, max_length=60)
    self_assessed_knowledge_level: str | None = None
    difficult_subjects: list[str] | None = None
    difficult_topics: list[str] | None = None
    preferred_learning_pace: str | None = None
    academic_goals: str | None = Field(default=None, max_length=1500)

    @field_validator("full_name", "academic_level", "course_or_stream", "preferred_learning_language", mode="before")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return value.strip()

    @field_validator("preferred_learning_style")
    @classmethod
    def validate_learning_style(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_learning_style(value)

    @field_validator("preferred_explanation_difficulty")
    @classmethod
    def validate_difficulty(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_difficulty(value)

    @field_validator("self_assessed_knowledge_level")
    @classmethod
    def validate_self_knowledge(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_self_knowledge(value)

    @field_validator("preferred_learning_pace")
    @classmethod
    def validate_learning_pace(cls, value: str | None) -> str | None:
        if value is None:
            return None
        return _normalize_learning_pace(value)

    @field_validator("areas_of_interest", "subjects_studied", "difficult_subjects", "difficult_topics")
    @classmethod
    def validate_string_lists(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return None
        return _clean_string_list(value)


class StudentResponse(BaseModel):
    """Public student account representation (never exposes hashed_password)."""

    id: int
    full_name: str
    email: EmailStr
    academic_level: str
    course_or_stream: str
    learning_preferences: dict[str, Any] = Field(default_factory=dict)
    account_status: str
    created_at: datetime
    updated_at: datetime
    profile: StudentProfileResponse | None = None

    model_config = ConfigDict(from_attributes=True)
