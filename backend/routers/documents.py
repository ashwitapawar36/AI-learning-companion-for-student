"""FastAPI routes for uploading, listing, previewing, reprocessing, and deleting study materials."""

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.models.student import Student
from backend.schemas.document import (
    DocumentDeleteResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentPreviewResponse,
    DocumentResponse,
    DocumentStatusResponse,
)
from backend.services.document_service import (
    delete_student_document,
    get_student_document_detail,
    get_student_document_preview,
    get_student_document_status,
    list_student_documents,
    reprocess_student_document,
    upload_and_ingest_document,
)
from backend.utils.dependencies import get_current_student

router = APIRouter(prefix="/api/documents", tags=["Study Materials"])


@router.post(
    "/upload",
    response_model=DocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
async def upload_study_material(
    file: UploadFile = File(...),
    subject_id: int = Form(...),
    topic_id: int | None = Form(default=None),
    title: str | None = Form(default=None),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    """Upload a private PDF, TXT, or DOCX study material and index it for RAG."""
    content = await file.read()
    return upload_and_ingest_document(
        db=db,
        student=current_student,
        raw_filename=file.filename,
        content=content,
        subject_id=subject_id,
        topic_id=topic_id,
        title=title,
    )


@router.get("", response_model=DocumentListResponse)
def list_study_materials(
    subject_id: int | None = Query(default=None),
    topic_id: int | None = Query(default=None),
    status_filter: str | None = Query(default=None),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> DocumentListResponse:
    """List study materials owned by the authenticated student."""
    return list_student_documents(
        db=db,
        student=current_student,
        subject_id=subject_id,
        topic_id=topic_id,
        status_filter=status_filter,
    )


@router.get("/{document_id}", response_model=DocumentDetailResponse)
def get_study_material(
    document_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> DocumentDetailResponse:
    """Retrieve metadata and chunk previews for one owned study material."""
    return get_student_document_detail(
        db=db,
        student=current_student,
        document_id=document_id,
    )


@router.get("/{document_id}/status", response_model=DocumentStatusResponse)
def get_study_material_status(
    document_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> DocumentStatusResponse:
    """Retrieve current ingestion status and counts for one owned study material."""
    return get_student_document_status(
        db=db,
        student=current_student,
        document_id=document_id,
    )


@router.get("/{document_id}/preview", response_model=DocumentPreviewResponse)
def preview_study_material(
    document_id: int,
    limit: int = Query(default=10, ge=1, le=50),
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> DocumentPreviewResponse:
    """Preview extracted chunks from an owned study material."""
    return get_student_document_preview(
        db=db,
        student=current_student,
        document_id=document_id,
        limit=limit,
    )


@router.post("/{document_id}/reprocess", response_model=DocumentResponse)
def reprocess_study_material(
    document_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> DocumentResponse:
    """Re-run extraction, chunking, embedding, and FAISS indexing on a stored document."""
    return reprocess_student_document(
        db=db,
        student=current_student,
        document_id=document_id,
    )


@router.delete("/{document_id}", response_model=DocumentDeleteResponse)
def delete_study_material(
    document_id: int,
    current_student: Student = Depends(get_current_student),
    db: Session = Depends(get_db),
) -> DocumentDeleteResponse:
    """Delete a study material, its chunks/vectors, stored file, and redact citations."""
    return delete_student_document(
        db=db,
        student=current_student,
        document_id=document_id,
    )
