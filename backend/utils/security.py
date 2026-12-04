"""Argon2 password hashing and JWT access-token utilities."""

from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from jwt import InvalidTokenError

from backend.config import get_settings

_password_hasher = PasswordHasher()
_MIN_SECRET_LENGTH = 32


class TokenValidationError(Exception):
    """Raised when a JWT access token is missing required claims, invalid, or expired."""


def _get_validated_secret() -> str:
    settings = get_settings()
    secret = settings.jwt_secret_key.strip()
    if len(secret) < _MIN_SECRET_LENGTH:
        raise RuntimeError(
            "JWT_SECRET_KEY is not configured or is shorter than 32 characters."
        )
    return secret


def hash_password(plain_password: str) -> str:
    """Hash a plain-text password using Argon2id."""
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against an Argon2 hash."""
    if not plain_password or not hashed_password:
        return False
    try:
        return _password_hasher.verify(hashed_password, plain_password)
    except (VerifyMismatchError, InvalidHashError, VerificationError):
        return False


def create_access_token(
    student_id: int,
    expires_delta: timedelta | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT access token with unique jti and expiration timestamp."""
    settings = get_settings()
    secret = _get_validated_secret()
    now = datetime.now(timezone.utc)
    delta = expires_delta or timedelta(minutes=settings.jwt_access_token_expire_minutes)
    expires_at = now + delta
    jti = uuid4().hex

    payload: dict[str, Any] = {
        "sub": str(student_id),
        "jti": jti,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, secret, algorithm=settings.jwt_algorithm)
    return token, jti, expires_at


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token without leaking secret configuration."""
    settings = get_settings()
    secret = _get_validated_secret()
    try:
        payload = jwt.decode(
            token,
            secret,
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "jti", "exp", "iat"]},
        )
    except InvalidTokenError as exc:
        raise TokenValidationError("Invalid or expired authentication token.") from exc

    if payload.get("type") != "access":
        raise TokenValidationError("Invalid authentication token type.")

    try:
        int(payload["sub"])
    except (TypeError, ValueError) as exc:
        raise TokenValidationError("Invalid authentication token subject.") from exc

    return payload
