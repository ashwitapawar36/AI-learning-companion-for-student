"""Isolated unit and API integration tests for Phase 1 auth and student profiles."""

from collections.abc import Generator
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from backend.config import get_settings
from backend.database import Base, get_db
from backend.main import app
from backend.models.student import Student
from backend.utils.security import (
    TokenValidationError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)

TEST_JWT_SECRET = "test-only-phase1-jwt-secret-key-with-more-than-32-chars"


@pytest.fixture()
def isolated_env(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[tuple[TestClient, sessionmaker[Session]], None, None]:
    """Provide an isolated SQLite DB, TestClient, and test JWT configuration."""
    monkeypatch.setenv("JWT_SECRET_KEY", TEST_JWT_SECRET)
    monkeypatch.setenv("JWT_ALGORITHM", "HS256")
    monkeypatch.setenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60")
    get_settings.cache_clear()

    db_file = tmp_path / "phase1_test.db"
    test_engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )
    Base.metadata.create_all(bind=test_engine)

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)
    try:
        yield client, TestingSessionLocal
    finally:
        app.dependency_overrides.clear()
        test_engine.dispose()
        get_settings.cache_clear()


def _register_sample_student(
    client: TestClient,
    email: str = "alex.student@example.edu",
    full_name: str = "Alex Student",
    password: str = "StudyPass123",
) -> dict:
    response = client.post(
        "/api/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_argon2_password_hashing_and_verification() -> None:
    """Passwords use Argon2id, verify accurately, and reject wrong inputs."""
    hashed = hash_password("MyStrongPass99")
    assert hashed.startswith("$argon2id$")
    assert hashed != "MyStrongPass99"
    assert verify_password("MyStrongPass99", hashed) is True
    assert verify_password("WrongPass99", hashed) is False
    assert verify_password("", hashed) is False


def test_jwt_creation_and_validation(isolated_env: tuple[TestClient, sessionmaker[Session]]) -> None:
    """JWT access tokens encode claims cleanly and reject tampering or expiration."""
    token, jti, _ = create_access_token(student_id=42)
    decoded = decode_access_token(token)
    assert decoded["sub"] == "42"
    assert decoded["jti"] == jti
    assert decoded["type"] == "access"

    with pytest.raises(TokenValidationError):
        decode_access_token(f"{token}tampered")

    expired_token, _, _ = create_access_token(
        student_id=42,
        expires_delta=timedelta(seconds=-5),
    )
    with pytest.raises(TokenValidationError):
        decode_access_token(expired_token)


def test_student_registration_and_duplicate_email_rejection(
    isolated_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Registration creates Student + Profile, hides password hash, and blocks duplicate emails."""
    client, session_factory = isolated_env
    data = _register_sample_student(client, email="Maya.Lee@University.EDU", full_name="Maya Lee")

    assert data["token_type"] == "bearer"
    assert isinstance(data["access_token"], str) and len(data["access_token"]) > 20
    student = data["student"]
    assert student["email"] == "maya.lee@university.edu"
    assert student["full_name"] == "Maya Lee"
    assert student["academic_level"] == "Undergraduate - Year 2"
    assert student["course_or_stream"] == "Computer Science"
    assert student["account_status"] == "active"
    assert "hashed_password" not in student
    assert "password" not in student
    assert student["profile"] is not None
    assert student["profile"]["daily_study_goal"] == 60

    with session_factory() as db:
        db_student = db.scalar(select(Student).where(Student.email == "maya.lee@university.edu"))
        assert db_student is not None
        assert db_student.hashed_password.startswith("$argon2id$")

    duplicate = client.post(
        "/api/auth/register",
        json={
            "full_name": "Maya Duplicate",
            "email": "maya.lee@university.edu",
            "password": "AnotherPass123",
            "academic_level": "Undergraduate - Year 3",
            "course_or_stream": "Data Science",
        },
    )
    assert duplicate.status_code == 409


def test_login_success_and_invalid_password_rejection(
    isolated_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Valid credentials return a JWT; wrong password or unknown email returns 401."""
    client, _ = isolated_env
    _register_sample_student(client, email="sam@example.edu", password="CorrectPass1")

    ok_resp = client.post(
        "/api/auth/login",
        json={"email": "SAM@example.edu", "password": "CorrectPass1"},
    )
    assert ok_resp.status_code == 200
    assert ok_resp.json()["student"]["email"] == "sam@example.edu"

    wrong_pw = client.post(
        "/api/auth/login",
        json={"email": "sam@example.edu", "password": "WrongPassword1"},
    )
    assert wrong_pw.status_code == 401

    unknown_email = client.post(
        "/api/auth/login",
        json={"email": "nobody@example.edu", "password": "CorrectPass1"},
    )
    assert unknown_email.status_code == 401


def test_unauthorized_access_and_cross_student_authorization(
    isolated_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Protected routes require valid JWT and forbid accessing other students' data."""
    client, _ = isolated_env

    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/students/profile").status_code == 401
    assert client.put("/api/students/profile", json={"daily_study_goal": 90}).status_code == 401
    assert (
        client.get(
            "/api/auth/me",
            headers={"Authorization": "Bearer invalid.jwt.token"},
        ).status_code
        == 401
    )

    student_a = _register_sample_student(client, email="alice@example.edu", full_name="Alice A")
    student_b = _register_sample_student(client, email="bob@example.edu", full_name="Bob B")

    headers_a = {"Authorization": f"Bearer {student_a['access_token']}"}
    self_resp = client.get(f"/api/students/{student_a['student']['id']}", headers=headers_a)
    assert self_resp.status_code == 200
    assert self_resp.json()["email"] == "alice@example.edu"

    other_resp = client.get(f"/api/students/{student_b['student']['id']}", headers=headers_a)
    assert other_resp.status_code == 403


def test_profile_retrieval_update_and_persistence(
    isolated_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Updating profile persists across endpoints and subsequent authenticated logins."""
    client, _ = isolated_env
    reg = _register_sample_student(client, email="priya@example.edu", full_name="Priya Nair", password="LearnAI2026")
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    get_resp = client.get("/api/students/profile", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["full_name"] == "Priya Nair"

    update_resp = client.put(
        "/api/students/profile",
        headers=headers,
        json={
            "full_name": "Priya R. Nair",
            "academic_level": "Undergraduate - Year 3",
            "course_or_stream": "Artificial Intelligence",
            "bio": "Preparing for machine learning and database exams.",
            "preferred_learning_style": "visual",
            "preferred_explanation_difficulty": "beginner",
            "daily_study_goal": 120,
            "areas_of_interest": ["Machine Learning", "Databases", "databases"],
            "learning_preferences": {"needs_worked_examples": True, "session_length_min": 30},
        },
    )
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["full_name"] == "Priya R. Nair"
    assert updated["academic_level"] == "Undergraduate - Year 3"
    assert updated["course_or_stream"] == "Artificial Intelligence"
    assert updated["learning_preferences"] == {"needs_worked_examples": True, "session_length_min": 30}
    assert updated["profile"]["bio"] == "Preparing for machine learning and database exams."
    assert updated["profile"]["preferred_learning_style"] == "Visual"
    assert updated["profile"]["preferred_explanation_difficulty"] == "beginner"
    assert updated["profile"]["daily_study_goal"] == 120
    assert updated["profile"]["areas_of_interest"] == ["Machine Learning", "Databases"]

    # Re-login in a fresh request cycle to prove persistence
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "priya@example.edu", "password": "LearnAI2026"},
    )
    assert login_resp.status_code == 200
    new_headers = {"Authorization": f"Bearer {login_resp.json()['access_token']}"}
    me_resp = client.get("/api/auth/me", headers=new_headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["profile"]["daily_study_goal"] == 120
    assert me_resp.json()["profile"]["preferred_learning_style"] == "Visual"


def test_logout_invalidates_token_and_allows_fresh_login(
    isolated_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    """Logging out revokes the active JWT jti immediately; subsequent reuse returns 401."""
    client, _ = isolated_env
    reg = _register_sample_student(client, email="rohan@example.edu", password="SecretPass77")
    old_token = reg["access_token"]
    old_headers = {"Authorization": f"Bearer {old_token}"}

    assert client.get("/api/auth/me", headers=old_headers).status_code == 200

    logout_resp = client.post("/api/auth/logout", headers=old_headers)
    assert logout_resp.status_code == 200
    assert logout_resp.json()["message"] == "Logged out successfully."

    # Reusing the invalidated token must fail everywhere
    assert client.get("/api/auth/me", headers=old_headers).status_code == 401
    assert client.get("/api/students/profile", headers=old_headers).status_code == 401
    assert client.post("/api/auth/logout", headers=old_headers).status_code == 401

    # Fresh login issues a new token with a distinct jti that works
    login_resp = client.post(
        "/api/auth/login",
        json={"email": "rohan@example.edu", "password": "SecretPass77"},
    )
    assert login_resp.status_code == 200
    new_token = login_resp.json()["access_token"]
    assert new_token != old_token
    assert client.get("/api/auth/me", headers={"Authorization": f"Bearer {new_token}"}).status_code == 200
