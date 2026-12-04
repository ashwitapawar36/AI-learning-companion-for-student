"""Student retrieval and profile management services."""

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
    """Update allowed student account fields and StudentProfile preferences."""
    profile = ensure_student_profile(db, student)

    if payload.full_name is not None:
        student.full_name = payload.full_name
    if payload.academic_level is not None:
        student.academic_level = payload.academic_level
    if payload.course_or_stream is not None:
        student.course_or_stream = payload.course_or_stream
    if payload.learning_preferences is not None:
        student.learning_preferences = payload.learning_preferences

    if payload.bio is not None:
        profile.bio = payload.bio
    if payload.preferred_learning_style is not None:
        profile.preferred_learning_style = payload.preferred_learning_style
    if payload.preferred_explanation_difficulty is not None:
        profile.preferred_explanation_difficulty = payload.preferred_explanation_difficulty
    if payload.daily_study_goal is not None:
        profile.daily_study_goal = payload.daily_study_goal
    if payload.areas_of_interest is not None:
        profile.areas_of_interest = payload.areas_of_interest

    db.add(student)
    db.add(profile)
    db.commit()

    refreshed = get_student_by_id(db, student.id)
    assert refreshed is not None
    return refreshed
