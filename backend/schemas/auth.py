"""Pydantic schemas for student registration, login, JWT tokens, and logout."""

from typing import Any

from pydantic import BaseModel, EmailStr, Field, field_validator

from backend.schemas.student import (
    StudentResponse,
    _clean_interests,
    _normalize_difficulty,
    _normalize_learning_style,
)


class StudentRegisterRequest(BaseModel):
    """Validated payload for registering a new student account and profile."""

    full_name: str = Field(min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    academic_level: str = Field(min_length=2, max_length=80)
    course_or_stream: str = Field(default="", max_length=120)
    learning_preferences: dict[str, Any] = Field(default_factory=dict)
    bio: str | None = Field(default=None, max_length=1000)
    preferred_learning_style: str = Field(default="Step-by-Step")
    preferred_explanation_difficulty: str = Field(default="intermediate")
    daily_study_goal: int = Field(default=60, ge=10, le=720)
    areas_of_interest: list[str] = Field(default_factory=list)

    @field_validator("full_name", "academic_level", "course_or_stream", mode="before")
    @classmethod
    def strip_strings(cls, value: str) -> str:
        return value.strip()

    @field_validator("full_name", "academic_level")
    @classmethod
    def reject_blank_required_text(cls, value: str) -> str:
        if len(value) < 2:
            raise ValueError("Must contain at least 2 non-whitespace characters.")
        return value

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()

    @field_validator("password")
    @classmethod
    def validate_password_strength(cls, value: str) -> str:
        if not any(ch.isalpha() for ch in value) or not any(ch.isdigit() for ch in value):
            raise ValueError("Password must include at least one letter and one number.")
        return value

    @field_validator("preferred_learning_style")
    @classmethod
    def validate_learning_style(cls, value: str) -> str:
        return _normalize_learning_style(value)

    @field_validator("preferred_explanation_difficulty")
    @classmethod
    def validate_difficulty(cls, value: str) -> str:
        return _normalize_difficulty(value)

    @field_validator("areas_of_interest")
    @classmethod
    def validate_interests(cls, value: list[str]) -> list[str]:
        return _clean_interests(value)


class StudentLoginRequest(BaseModel):
    """Credentials payload for student authentication."""

    email: EmailStr
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email", mode="before")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.strip().lower()


class TokenResponse(BaseModel):
    """Bearer JWT response returned after successful registration or login."""

    access_token: str
    token_type: str = "bearer"
    expires_in_minutes: int
    student: StudentResponse


class LogoutResponse(BaseModel):
    """Confirmation payload returned after invalidating the active JWT."""

    message: str
    detail: str
