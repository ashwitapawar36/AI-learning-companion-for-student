"""Learning Resource library CRUD, student document linking, saved/completed state, and deletion scrubbing."""

from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.models.academic_goal import AcademicGoal
from backend.models.document import Document
from backend.models.learning_resource import (
    LearningResource,
    ResourceRecommendation,
    SavedResource,
)
from backend.models.practice import PracticeQuestion
from backend.models.student import Student
from backend.models.study_plan import StudyPlanActivity
from backend.models.subject import Subject, Topic
from backend.schemas.resource import (
    LearningResourceCreateRequest,
    LearningResourceListResponse,
    LearningResourceResponse,
    SavedResourceActionResponse,
)


def _visible_resources_query(db: Session, student: Student):
    """Return active LearningResources visible strictly to `student`."""
    return db.query(LearningResource).filter(
        LearningResource.is_active.is_(True),
        or_(
            LearningResource.created_by_student_id.is_(None),
            LearningResource.created_by_student_id == student.id,
        ),
    )


def _get_visible_resource(db: Session, student: Student, resource_id: int) -> LearningResource:
    res = db.query(LearningResource).filter(LearningResource.id == resource_id).first()
    if res is None or not res.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Learning resource not found.",
        )
    if res.created_by_student_id is not None and res.created_by_student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this private learning resource.",
        )
    return res


def _serialize_resource(
    res: LearningResource,
    subject_map: dict[int, str],
    topic_map: dict[int, str],
    saved_row: SavedResource | None,
) -> LearningResourceResponse:
    return LearningResourceResponse(
        id=res.id,
        subject_id=res.subject_id,
        subject_name=subject_map.get(res.subject_id),
        topic_id=res.topic_id,
        topic_name=topic_map.get(res.topic_id) if res.topic_id else None,
        document_id=res.document_id,
        conversation_id=res.conversation_id,
        created_by_student_id=res.created_by_student_id,
        title=res.title,
        description=res.description,
        resource_type=res.resource_type,
        difficulty_level=res.difficulty_level,
        estimated_minutes=res.estimated_minutes,
        source_type=res.source_type,
        source_url=res.source_url,
        content_excerpt=res.content_excerpt,
        verification_status=res.verification_status,
        verified_at=res.verified_at,
        is_active=res.is_active,
        is_saved=bool(saved_row.is_saved) if saved_row else False,
        is_completed=bool(saved_row.is_completed) if saved_row else False,
        completed_at=saved_row.completed_at if saved_row else None,
        created_at=res.created_at,
    )


def sync_student_documents_as_resources(db: Session, student: Student) -> None:
    """Expose student-owned Indexed Phase 3 documents as LearningResources without duplicating files."""
    indexed_docs = (
        db.query(Document)
        .filter(Document.student_id == student.id, Document.status == "Indexed")
        .all()
    )
    existing_by_doc_id = {
        r.document_id: r
        for r in db.query(LearningResource)
        .filter(
            LearningResource.created_by_student_id == student.id,
            LearningResource.document_id.is_not(None),
        )
        .all()
    }
    created_any = False
    for doc in indexed_docs:
        if doc.id in existing_by_doc_id:
            res = existing_by_doc_id[doc.id]
            if not res.is_active:
                res.is_active = True
                res.verification_status = "verified"
                created_any = True
            continue
        res_type = "uploaded_textbook" if doc.file_type == "pdf" else "lecture_notes"
        est = max(15, min(90, (doc.chunk_count or 1) * 5))
        db.add(
            LearningResource(
                subject_id=doc.subject_id,
                topic_id=doc.topic_id,
                document_id=doc.id,
                created_by_student_id=student.id,
                title=doc.title,
                description=f"Your private {doc.file_type.upper()} study material ({doc.chunk_count} indexed chunks).",
                resource_type=res_type,
                difficulty_level="Intermediate",
                estimated_minutes=est,
                source_type="student_document",
                source_url=None,
                content_excerpt=None,
                verification_status="verified",
                verified_at=doc.updated_at,
                is_active=True,
            )
        )
        created_any = True
    if created_any:
        db.commit()


def list_resources(
    db: Session,
    student: Student,
    subject_id: int | None = None,
    topic_id: int | None = None,
    difficulty: str | None = None,
    search: str | None = None,
) -> LearningResourceListResponse:
    """List curated and student-owned active resources with filters."""
    sync_student_documents_as_resources(db, student)
    query = _visible_resources_query(db, student)
    if subject_id is not None:
        query = query.filter(LearningResource.subject_id == subject_id)
    if topic_id is not None:
        query = query.filter(LearningResource.topic_id == topic_id)
    if difficulty:
        query = query.filter(LearningResource.difficulty_level == difficulty)

    rows = query.order_by(LearningResource.created_at.desc(), LearningResource.id.desc()).all()
    if search and search.strip():
        needle = search.strip().lower()
        rows = [
            r
            for r in rows
            if needle in r.title.lower() or needle in r.description.lower()
        ]

    saved_map = {
        s.resource_id: s
        for s in db.query(SavedResource).filter(SavedResource.student_id == student.id).all()
    }
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    items = [_serialize_resource(r, subject_map, topic_map, saved_map.get(r.id)) for r in rows]
    return LearningResourceListResponse(resources=items, total_count=len(items))


def get_resource_detail(db: Session, student: Student, resource_id: int) -> LearningResourceResponse:
    res = _get_visible_resource(db, student, resource_id)
    saved_row = (
        db.query(SavedResource)
        .filter(SavedResource.student_id == student.id, SavedResource.resource_id == res.id)
        .first()
    )
    subj = db.query(Subject.name).filter(Subject.id == res.subject_id).first()
    top = db.query(Topic.name).filter(Topic.id == res.topic_id).first() if res.topic_id else None
    return _serialize_resource(
        res,
        {res.subject_id: subj[0]} if subj else {},
        {res.topic_id: top[0]} if (res.topic_id and top) else {},
        saved_row,
    )


def create_student_resource(
    db: Session,
    student: Student,
    payload: LearningResourceCreateRequest,
) -> LearningResourceResponse:
    """Create a student-supplied learning resource (always labeled student_custom & unverified unless checked)."""
    subj = db.query(Subject).filter(Subject.id == payload.subject_id).first()
    if subj is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Subject not found.")
    top = None
    if payload.topic_id is not None:
        top = db.query(Topic).filter(Topic.id == payload.topic_id).first()
        if top is None or top.subject_id != subj.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected topic does not belong to selected subject.",
            )

    res = LearningResource(
        subject_id=subj.id,
        topic_id=top.id if top else None,
        created_by_student_id=student.id,
        title=payload.title.strip(),
        description=payload.description.strip(),
        resource_type=payload.resource_type,
        difficulty_level=payload.difficulty_level,
        estimated_minutes=payload.estimated_minutes,
        source_type="student_custom",
        source_url=payload.source_url,
        verification_status="unverified",
        is_active=True,
    )
    db.add(res)
    db.flush()
    saved = SavedResource(student_id=student.id, resource_id=res.id, is_saved=True, is_completed=False)
    db.add(saved)
    db.commit()
    db.refresh(res)
    return _serialize_resource(
        res,
        {subj.id: subj.name},
        {top.id: top.name} if top else {},
        saved,
    )


def save_or_unsave_resource(
    db: Session,
    student: Student,
    resource_id: int,
    save: bool = True,
) -> SavedResourceActionResponse:
    res = _get_visible_resource(db, student, resource_id)
    row = (
        db.query(SavedResource)
        .filter(SavedResource.student_id == student.id, SavedResource.resource_id == res.id)
        .first()
    )
    if row is None:
        row = SavedResource(
            student_id=student.id,
            resource_id=res.id,
            is_saved=save,
            is_completed=False,
        )
        db.add(row)
    else:
        row.is_saved = save
    db.commit()
    return SavedResourceActionResponse(
        resource_id=res.id,
        is_saved=row.is_saved,
        is_completed=row.is_completed,
        message="Saved to your library." if save else "Removed from saved resources.",
    )


def complete_resource(
    db: Session,
    student: Student,
    resource_id: int,
) -> SavedResourceActionResponse:
    res = _get_visible_resource(db, student, resource_id)
    row = (
        db.query(SavedResource)
        .filter(SavedResource.student_id == student.id, SavedResource.resource_id == res.id)
        .first()
    )
    now = datetime.now(timezone.utc)
    if row is None:
        row = SavedResource(
            student_id=student.id,
            resource_id=res.id,
            is_saved=True,
            is_completed=True,
            completed_at=now,
        )
        db.add(row)
    else:
        row.is_completed = True
        row.completed_at = now
    db.commit()
    return SavedResourceActionResponse(
        resource_id=res.id,
        is_saved=row.is_saved,
        is_completed=True,
        message="Marked learning resource as studied.",
    )


def list_saved_resources(db: Session, student: Student) -> LearningResourceListResponse:
    rows = (
        db.query(LearningResource, SavedResource)
        .join(SavedResource, SavedResource.resource_id == LearningResource.id)
        .filter(
            SavedResource.student_id == student.id,
            SavedResource.is_saved.is_(True),
            LearningResource.is_active.is_(True),
        )
        .order_by(SavedResource.updated_at.desc())
        .all()
    )
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    items = [_serialize_resource(r, subject_map, topic_map, s) for r, s in rows]
    return LearningResourceListResponse(resources=items, total_count=len(items))


def scrub_deleted_document_from_phase4(db: Session, student_id: int, document_id: int) -> None:
    """Remove deleted source document references, recommendations, excerpts, and plan links cleanly."""
    # 1. Deactivate student-document resources & scrub excerpts
    doc_resources = (
        db.query(LearningResource)
        .filter(
            LearningResource.document_id == document_id,
            LearningResource.created_by_student_id == student_id,
        )
        .all()
    )
    for r in doc_resources:
        r.is_active = False
        r.verification_status = "source_deleted"
        r.content_excerpt = None
        r.document_id = None

    # 2. Deactivate & redact recommendations citing the deleted document
    recs = (
        db.query(ResourceRecommendation)
        .filter(
            ResourceRecommendation.student_id == student_id,
            ResourceRecommendation.document_id == document_id,
        )
        .all()
    )
    for rec in recs:
        rec.is_active = False
        rec.excerpt_preview = None
        rec.document_id = None

    # 3. Mark dependent study plan activities as resource_unavailable
    acts = (
        db.query(StudyPlanActivity)
        .filter(
            StudyPlanActivity.student_id == student_id,
            StudyPlanActivity.document_id == document_id,
        )
        .all()
    )
    for a in acts:
        a.resource_unavailable = True
        a.document_id = None

    # 4. Redact source excerpt from generated practice questions while retaining immutable session scores
    gen_qs = (
        db.query(PracticeQuestion)
        .filter(
            PracticeQuestion.student_id == student_id,
            PracticeQuestion.document_id == document_id,
        )
        .all()
    )
    for gq in gen_qs:
        gq.source_deleted = True
        gq.source_excerpt = "[Source document deleted by student]"
        gq.document_id = None
        gq.is_active = False


def scrub_deleted_conversation_from_phase4(db: Session, student_id: int, conversation_id: int) -> None:
    """Deactivate saved-tutor-answer resources linked to a deleted conversation."""
    rows = (
        db.query(LearningResource)
        .filter(
            LearningResource.created_by_student_id == student_id,
            LearningResource.conversation_id == conversation_id,
        )
        .all()
    )
    for r in rows:
        r.is_active = False
        r.verification_status = "source_deleted"
        r.content_excerpt = None
        r.conversation_id = None
