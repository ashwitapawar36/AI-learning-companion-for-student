"""Authentication API endpoints: register, login, current user, and logout."""

from typing import Any

from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.database import get_db
from backend.models.student import Student
from backend.schemas.auth import (
    LogoutResponse,
    StudentLoginRequest,
    StudentRegisterRequest,
    TokenResponse,
)
from backend.schemas.student import StudentResponse
from backend.services.auth_service import (
    authenticate_student,
    register_student,
    revoke_token,
)
from backend.utils.dependencies import get_current_auth_context, get_current_student
from backend.utils.security import create_access_token

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=TokenResponse,
    status_code=status.HTTP_201_CREATED,
)
def register(
    payload: StudentRegisterRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Register a new student account, create initial profile, and issue a JWT."""
    student = register_student(db, payload)
    token, _, _ = create_access_token(student.id)
    settings = get_settings()
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        student=StudentResponse.model_validate(student),
    )


@router.post("/login", response_model=TokenResponse)
def login(
    payload: StudentLoginRequest,
    db: Session = Depends(get_db),
) -> TokenResponse:
    """Authenticate an existing student and issue a signed JWT access token."""
    student = authenticate_student(db, payload)
    token, _, _ = create_access_token(student.id)
    settings = get_settings()
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in_minutes=settings.jwt_access_token_expire_minutes,
        student=StudentResponse.model_validate(student),
    )


@router.get("/me", response_model=StudentResponse)
def read_current_student(
    current_student: Student = Depends(get_current_student),
) -> StudentResponse:
    """Return the currently authenticated student's account and profile."""
    return StudentResponse.model_validate(current_student)


@router.post("/logout", response_model=LogoutResponse)
def logout(
    auth_context: tuple[Student, dict[str, Any]] = Depends(get_current_auth_context),
    db: Session = Depends(get_db),
) -> LogoutResponse:
    """Invalidate the caller's active JWT so it can no longer be used."""
    student, token_payload = auth_context
    revoke_token(
        db=db,
        jti=token_payload["jti"],
        student_id=student.id,
        exp_timestamp=int(token_payload["exp"]),
    )
    return LogoutResponse(
        message="Logged out successfully.",
        detail="Access token has been invalidated.",
    )
