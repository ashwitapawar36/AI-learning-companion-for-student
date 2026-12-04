"""Authentication, registration, and token revocation services."""

import logging
from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from backend.models.student import Student, StudentProfile
from backend.models.token import RevokedToken
from backend.schemas.auth import StudentLoginRequest, StudentRegisterRequest
from backend.utils.security import hash_password, verify_password

logger = logging.getLogger(__name__)


def register_student(db: Session, payload: StudentRegisterRequest) -> Student:
    """Register a new student and initialize their learning profile atomically."""
    normalized_email = payload.email.strip().lower()
    existing = db.scalar(select(Student).where(Student.email == normalized_email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    student = Student(
        full_name=payload.full_name,
        email=normalized_email,
        hashed_password=hash_password(payload.password),
        academic_level=payload.academic_level,
        course_or_stream=payload.course_or_stream,
        learning_preferences=payload.learning_preferences,
        account_status="active",
    )
    profile = StudentProfile(
        student=student,
        bio=payload.bio,
        preferred_learning_style=payload.preferred_learning_style,
        preferred_explanation_difficulty=payload.preferred_explanation_difficulty,
        daily_study_goal=payload.daily_study_goal,
        areas_of_interest=payload.areas_of_interest,
    )

    try:
        db.add(student)
        db.add(profile)
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        logger.warning("Duplicate registration attempt rejected: %s", type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        ) from exc

    created = db.scalar(
        select(Student)
        .options(joinedload(Student.profile))
        .where(Student.id == student.id)
    )
    assert created is not None
    return created


def authenticate_student(db: Session, payload: StudentLoginRequest) -> Student:
    """Validate student credentials against Argon2 password hash and account status."""
    normalized_email = payload.email.strip().lower()
    student = db.scalar(
        select(Student)
        .options(joinedload(Student.profile))
        .where(Student.email == normalized_email)
    )

    if student is None or not verify_password(payload.password, student.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if student.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student account is inactive.",
        )

    return student


def revoke_token(db: Session, jti: str, student_id: int, exp_timestamp: int) -> None:
    """Persistently invalidate a JWT by recording its jti in revoked_tokens."""
    existing = db.scalar(select(RevokedToken).where(RevokedToken.jti == jti))
    if existing is not None:
        return

    expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
    revoked = RevokedToken(
        jti=jti,
        student_id=student_id,
        expires_at=expires_at,
    )
    db.add(revoked)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()


def is_token_revoked(db: Session, jti: str) -> bool:
    """Return True when a JWT's jti has already been revoked via logout."""
    return db.scalar(select(RevokedToken.id).where(RevokedToken.jti == jti)) is not None
