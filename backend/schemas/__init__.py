"""Pydantic request and response schemas package."""

from backend.schemas.auth import (
    LogoutResponse,
    StudentLoginRequest,
    StudentRegisterRequest,
    TokenResponse,
)
from backend.schemas.student import (
    ALLOWED_DIFFICULTIES,
    ALLOWED_LEARNING_STYLES,
    StudentProfileResponse,
    StudentProfileUpdate,
    StudentResponse,
)

__all__ = [
    "ALLOWED_DIFFICULTIES",
    "ALLOWED_LEARNING_STYLES",
    "LogoutResponse",
    "StudentLoginRequest",
    "StudentProfileResponse",
    "StudentProfileUpdate",
    "StudentRegisterRequest",
    "StudentResponse",
    "TokenResponse",
]
