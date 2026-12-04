"""FastAPI authentication and authorization dependencies."""

from typing import Any

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.services.auth_service import is_token_revoked
from backend.services.student_service import get_student_by_id
from backend.utils.security import TokenValidationError, decode_access_token

_bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_auth_context(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer_scheme),
    db: Session = Depends(get_db),
) -> tuple[Student, dict[str, Any]]:
    """Validate Bearer JWT, check token revocation, and load the active student."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise _unauthorized("Authentication credentials were not provided.")

    try:
        payload = decode_access_token(credentials.credentials)
    except TokenValidationError as exc:
        raise _unauthorized(str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Authentication service is misconfigured.",
        ) from exc

    if is_token_revoked(db, payload["jti"]):
        raise _unauthorized("Token has been invalidated. Please log in again.")

    student_id = int(payload["sub"])
    student = get_student_by_id(db, student_id)
    if student is None:
        raise _unauthorized("Authenticated student account was not found.")

    if student.account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Student account is inactive.",
        )

    return student, payload


def get_current_student(
    auth_context: tuple[Student, dict[str, Any]] = Depends(get_current_auth_context),
) -> Student:
    """Return the currently authenticated active Student."""
    student, _ = auth_context
    return student
