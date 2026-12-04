"""Student retrieval, profile management, and learning profile completion services."""

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from backend.models.student import Student, StudentProfile
from backend.schemas.student import StudentProfileUpdate


def get_student_by_id(db: Session, student_id: int) -> Student | None:
    """Fetch a student record with its 1-to-1 profile eagerly loaded."""
    return db.scalar(
        select(Student)
        .options(joinedload(Student.profile))
        .where(Student.id == student_id)
    )


def ensure_student_profile(db: Session, student: Student) -> StudentProfile:
    """Guarantee a student has an associated StudentProfile row."""
    if student.profile is not None:
        return student.profile

    profile = StudentProfile(student_id=student.id)
    db.add(profile)
    db.commit()
    db.refresh(profile)
    db.refresh(student)
    return profile


def update_student_and_profile(
    db: Session,
    student: Student,
    payload: StudentProfileUpdate,
) -> Student:
    """Update allowed student account fields and extended StudentProfile preferences."""
    profile = ensure_student_profile(db, student)

    if payload.full_name is not None:
        student.full_name = payload.full_name
    if payload.academic_level is not None:
        student.academic_level = payload.academic_level
    if payload.course_or_stream is not None:
        student.course_or_stream = payload.course_or_stream
    if payload.learning_preferences is not None:
        student.learning_preferences = payload.learning_preferences

    profile_fields = (
        "bio",
        "preferred_learning_style",
        "preferred_explanation_difficulty",
        "daily_study_goal",
        "areas_of_interest",
        "subjects_studied",
        "learning_objectives",
        "preferred_learning_language",
        "self_assessed_knowledge_level",
        "difficult_subjects",
        "difficult_topics",
        "preferred_learning_pace",
        "academic_goals",
    )
    for field_name in profile_fields:
        value = getattr(payload, field_name)
        if value is not None:
            setattr(profile, field_name, value)

    db.add(student)
    db.add(profile)
    db.commit()

    refreshed = get_student_by_id(db, student.id)
    assert refreshed is not None
    return refreshed


def build_learning_profile_payload(student: Student) -> dict[str, Any]:
    """Build learning profile view with transparent completion percentage."""
    profile = student.profile
    checks: list[tuple[str, bool]] = [
        ("Full name", bool(student.full_name and student.full_name.strip())),
        ("Academic level", bool(student.academic_level and student.academic_level.strip())),
        ("Course or stream", bool(student.course_or_stream and student.course_or_stream.strip())),
        ("Bio", bool(profile and profile.bio and profile.bio.strip())),
        ("Areas of interest", bool(profile and profile.areas_of_interest)),
        ("Subjects studied", bool(profile and profile.subjects_studied)),
        ("Learning objectives", bool(profile and profile.learning_objectives and profile.learning_objectives.strip())),
        ("Academic goals", bool(profile and profile.academic_goals and profile.academic_goals.strip())),
        (
            "Difficult subjects or topics",
            bool(profile and (profile.difficult_subjects or profile.difficult_topics)),
        ),
        (
            "Study preferences",
            bool(
                profile
                and profile.preferred_learning_style
                and profile.preferred_learning_pace
                and profile.preferred_learning_language
            ),
        ),
    ]
    completed_count = sum(1 for _, ok in checks if ok)
    completion_pct = round((completed_count / len(checks)) * 100)
    missing = [label for label, ok in checks if not ok]

    return {
        "student_id": student.id,
        "full_name": student.full_name,
        "email": student.email,
        "academic_level": student.academic_level,
        "course_or_stream": student.course_or_stream,
        "learning_preferences": student.learning_preferences or {},
        "bio": profile.bio if profile else None,
        "preferred_learning_style": profile.preferred_learning_style if profile else "Step-by-Step",
        "preferred_explanation_difficulty": profile.preferred_explanation_difficulty if profile else "intermediate",
        "daily_study_goal": profile.daily_study_goal if profile else 60,
        "areas_of_interest": (profile.areas_of_interest or []) if profile else [],
        "subjects_studied": (profile.subjects_studied or []) if profile else [],
        "learning_objectives": profile.learning_objectives if profile else None,
        "preferred_learning_language": profile.preferred_learning_language if profile else "English",
        "self_assessed_knowledge_level": profile.self_assessed_knowledge_level if profile else "Beginner",
        "difficult_subjects": (profile.difficult_subjects or []) if profile else [],
        "difficult_topics": (profile.difficult_topics or []) if profile else [],
        "preferred_learning_pace": profile.preferred_learning_pace if profile else "moderate",
        "academic_goals": profile.academic_goals if profile else None,
        "profile_completion_percentage": completion_pct,
        "missing_profile_fields": missing,
        "updated_at": profile.updated_at if profile else student.updated_at,
    }
