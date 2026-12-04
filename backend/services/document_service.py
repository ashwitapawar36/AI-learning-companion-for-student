"""Study material upload, ingestion orchestration, preview, reprocess, and atomic delete."""

from pathlib import Path

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.conversation import MessageCitation
from backend.models.document import Document
from backend.models.document_chunk import DocumentChunk
from backend.models.student import Student
from backend.models.subject import Subject, Topic
from backend.schemas.document import (
    DocumentChunkPreview,
    DocumentDeleteResponse,
    DocumentDetailResponse,
    DocumentListResponse,
    DocumentPreviewResponse,
    DocumentResponse,
    DocumentStatusResponse,
)
from backend.services.chunking_service import chunk_extracted_blocks
from backend.services.document_parser_service import DocumentParseError, parse_document_file
from backend.services.embedding_service import EmbeddingService, get_embedding_service
from backend.services.vector_store_service import StudentVectorStore, get_vector_store
from backend.utils.file_validation import (
    resolve_student_upload_path,
    validate_uploaded_file,
)


def _validate_subject_topic(
    db: Session,
    subject_id: int,
    topic_id: int | None,
) -> tuple[Subject, Topic | None]:
    subject = db.query(Subject).filter(Subject.id == subject_id).first()
    if subject is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Subject {subject_id} not found.",
        )
    topic: Topic | None = None
    if topic_id is not None:
        topic = db.query(Topic).filter(Topic.id == topic_id).first()
        if topic is None or topic.subject_id != subject.id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected topic does not belong to the selected subject.",
            )
    return subject, topic


def _to_document_response(
    doc: Document,
    subject_name: str | None,
    topic_name: str | None,
) -> DocumentResponse:
    return DocumentResponse(
        id=doc.id,
        student_id=doc.student_id,
        subject_id=doc.subject_id,
        subject_name=subject_name,
        topic_id=doc.topic_id,
        topic_name=topic_name,
        title=doc.title,
        original_filename=doc.original_filename,
        file_type=doc.file_type,
        file_size_bytes=doc.file_size_bytes,
        status=doc.status,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message,
        created_at=doc.created_at,
        updated_at=doc.updated_at,
    )


def _lookup_subject_topic_names(
    db: Session,
    subject_id: int,
    topic_id: int | None,
) -> tuple[str | None, str | None]:
    subj = db.query(Subject.name).filter(Subject.id == subject_id).first()
    subject_name = subj[0] if subj else None
    topic_name = None
    if topic_id is not None:
        top = db.query(Topic.name).filter(Topic.id == topic_id).first()
        topic_name = top[0] if top else None
    return subject_name, topic_name


def get_owned_document(db: Session, student: Student, document_id: int) -> Document:
    """Fetch a document strictly scoped to the authenticated student."""
    doc = db.query(Document).filter(Document.id == document_id).first()
    if doc is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Study material not found.",
        )
    if doc.student_id != student.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this study material.",
        )
    return doc


def _ingest_document_into_vectors(
    db: Session,
    document: Document,
    file_path: Path,
    embedder: EmbeddingService,
    vector_store: StudentVectorStore,
) -> None:
    """Execute extraction -> chunking -> embedding -> PostgreSQL + FAISS sync for a document."""
    document.status = "Processing"
    document.error_message = None
    db.commit()

    try:
        parsed = parse_document_file(file_path, document.file_type)
        chunks = chunk_extracted_blocks(
            blocks=parsed.blocks,
            embedding_service=embedder,
        )
        if not chunks:
            raise DocumentParseError("Document produced zero usable text chunks after cleaning.")

        # Clear any old chunks & vectors if reprocessing
        existing_chunk_ids = [
            row[0]
            for row in db.query(DocumentChunk.id)
            .filter(DocumentChunk.document_id == document.id)
            .all()
        ]
        if existing_chunk_ids:
            vector_store.remove_chunk_ids(
                db=db,
                student_id=document.student_id,
                chunk_ids=existing_chunk_ids,
                embedding_model=embedder.model_name,
            )
            db.query(DocumentChunk).filter(DocumentChunk.document_id == document.id).delete()
            db.flush()

        chunk_models: list[DocumentChunk] = []
        for seg in chunks:
            cm = DocumentChunk(
                document_id=document.id,
                student_id=document.student_id,
                subject_id=document.subject_id,
                topic_id=document.topic_id,
                chunk_index=seg.chunk_index,
                chunk_text=seg.chunk_text,
                page_number=seg.page_number,
                page_range=seg.page_range,
                section_heading=seg.section_heading,
                token_count=seg.token_count,
                embedding_model=embedder.model_name,
            )
            db.add(cm)
            chunk_models.append(cm)
        db.flush()  # Populate database IDs matching FAISS vector IDs 1-to-1

        vectors = embedder.embed_passages([cm.chunk_text for cm in chunk_models])
        vector_store.add_chunk_vectors(
            db=db,
            student_id=document.student_id,
            chunk_ids=[cm.id for cm in chunk_models],
            document_id=document.id,
            vectors=vectors,
            embedding_model=embedder.model_name,
        )

        document.status = "Indexed"
        document.page_count = parsed.page_count
        document.chunk_count = len(chunk_models)
        document.error_message = None
        db.commit()
        db.refresh(document)

    except DocumentParseError as exc:
        db.rollback()
        failed_doc = db.query(Document).filter(Document.id == document.id).first()
        if failed_doc is not None:
            failed_doc.status = "Failed"
            failed_doc.chunk_count = 0
            failed_doc.error_message = str(exc)[:1000]
            db.commit()
            db.refresh(failed_doc)
    except Exception as exc:
        db.rollback()
        failed_doc = db.query(Document).filter(Document.id == document.id).first()
        if failed_doc is not None:
            failed_doc.status = "Failed"
            failed_doc.chunk_count = 0
            failed_doc.error_message = f"Indexing failed unexpectedly: {exc}"[:1000]
            db.commit()
            db.refresh(failed_doc)


def upload_and_ingest_document(
    db: Session,
    student: Student,
    raw_filename: str | None,
    content: bytes,
    subject_id: int,
    topic_id: int | None = None,
    title: str | None = None,
    upload_base_dir: str | Path | None = None,
    embedding_service: EmbeddingService | None = None,
    vector_store: StudentVectorStore | None = None,
) -> DocumentResponse:
    """Validate, deduplicate, save privately, and ingest a student's study material."""
    settings = get_settings()
    subject, topic = _validate_subject_topic(db, subject_id, topic_id)
    validated = validate_uploaded_file(
        raw_filename=raw_filename,
        content=content,
        max_upload_size_mb=settings.max_upload_size_mb,
        title=title,
    )

    # Student-scoped SHA-256 deduplication check
    existing = (
        db.query(Document)
        .filter(
            Document.student_id == student.id,
            Document.file_hash == validated.file_hash,
        )
        .first()
    )
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                f"You already uploaded an identical file ('{existing.title}', "
                f"document #{existing.id}, status: {existing.status})."
            ),
        )

    storage_root = Path(upload_base_dir or settings.resolve_upload_dir())
    dest_path = resolve_student_upload_path(storage_root, student.id, validated.storage_filename)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    dest_path.write_bytes(content)

    doc = Document(
        student_id=student.id,
        subject_id=subject.id,
        topic_id=topic.id if topic else None,
        title=validated.title,
        original_filename=validated.original_filename,
        storage_filename=validated.storage_filename,
        file_type=validated.file_type,
        file_size_bytes=validated.file_size_bytes,
        file_hash=validated.file_hash,
        status="Uploaded",
        chunk_count=0,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    embedder = embedding_service or get_embedding_service()
    store = vector_store or get_vector_store()
    _ingest_document_into_vectors(
        db=db,
        document=doc,
        file_path=dest_path,
        embedder=embedder,
        vector_store=store,
    )
    db.refresh(doc)
    return _to_document_response(
        doc=doc,
        subject_name=subject.name,
        topic_name=topic.name if topic else None,
    )


def list_student_documents(
    db: Session,
    student: Student,
    subject_id: int | None = None,
    topic_id: int | None = None,
    status_filter: str | None = None,
) -> DocumentListResponse:
    """Return all study materials belonging to the authenticated student."""
    query = db.query(Document).filter(Document.student_id == student.id)
    if subject_id is not None:
        query = query.filter(Document.subject_id == subject_id)
    if topic_id is not None:
        query = query.filter(Document.topic_id == topic_id)
    if status_filter:
        query = query.filter(Document.status == status_filter)

    docs = query.order_by(Document.created_at.desc(), Document.id.desc()).all()
    subject_map = {s.id: s.name for s in db.query(Subject).all()}
    topic_map = {t.id: t.name for t in db.query(Topic).all()}
    items = [
        _to_document_response(
            doc=doc,
            subject_name=subject_map.get(doc.subject_id),
            topic_name=topic_map.get(doc.topic_id) if doc.topic_id else None,
        )
        for doc in docs
    ]
    return DocumentListResponse(documents=items, total_count=len(items))


def get_student_document_detail(
    db: Session,
    student: Student,
    document_id: int,
    preview_limit: int = 5,
) -> DocumentDetailResponse:
    """Return full document metadata and a sample of its extracted chunks."""
    doc = get_owned_document(db, student, document_id)
    subject_name, topic_name = _lookup_subject_topic_names(db, doc.subject_id, doc.topic_id)
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(preview_limit)
        .all()
    )
    return DocumentDetailResponse(
        **_to_document_response(doc, subject_name, topic_name).model_dump(),
        preview_chunks=[DocumentChunkPreview.model_validate(c) for c in chunks],
    )


def get_student_document_status(
    db: Session,
    student: Student,
    document_id: int,
) -> DocumentStatusResponse:
    """Return compact ingestion status payload for polling."""
    doc = get_owned_document(db, student, document_id)
    return DocumentStatusResponse(
        document_id=doc.id,
        title=doc.title,
        status=doc.status,
        page_count=doc.page_count,
        chunk_count=doc.chunk_count,
        error_message=doc.error_message,
        updated_at=doc.updated_at,
    )


def get_student_document_preview(
    db: Session,
    student: Student,
    document_id: int,
    limit: int = 10,
) -> DocumentPreviewResponse:
    """Return up to `limit` chunk previews for an owned study material."""
    doc = get_owned_document(db, student, document_id)
    chunks = (
        db.query(DocumentChunk)
        .filter(DocumentChunk.document_id == doc.id)
        .order_by(DocumentChunk.chunk_index.asc())
        .limit(limit)
        .all()
    )
    return DocumentPreviewResponse(
        document_id=doc.id,
        title=doc.title,
        status=doc.status,
        total_chunks=doc.chunk_count,
        chunks=[DocumentChunkPreview.model_validate(c) for c in chunks],
    )


def reprocess_student_document(
    db: Session,
    student: Student,
    document_id: int,
    upload_base_dir: str | Path | None = None,
    embedding_service: EmbeddingService | None = None,
    vector_store: StudentVectorStore | None = None,
) -> DocumentResponse:
    """Re-run extraction, chunking, embedding, and FAISS indexing on a stored document."""
    settings = get_settings()
    doc = get_owned_document(db, student, document_id)
    storage_root = Path(upload_base_dir or settings.resolve_upload_dir())
    file_path = resolve_student_upload_path(storage_root, student.id, doc.storage_filename)
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file for this document is missing from disk and cannot be reprocessed.",
        )

    embedder = embedding_service or get_embedding_service()
    store = vector_store or get_vector_store()
    _ingest_document_into_vectors(
        db=db,
        document=doc,
        file_path=file_path,
        embedder=embedder,
        vector_store=store,
    )
    db.refresh(doc)
    subject_name, topic_name = _lookup_subject_topic_names(db, doc.subject_id, doc.topic_id)
    return _to_document_response(doc, subject_name, topic_name)


def delete_student_document(
    db: Session,
    student: Student,
    document_id: int,
    upload_base_dir: str | Path | None = None,
    embedding_service: EmbeddingService | None = None,
    vector_store: StudentVectorStore | None = None,
) -> DocumentDeleteResponse:
    """Delete stored file, DB chunks, FAISS vectors, and redact historical citation excerpts."""
    settings = get_settings()
    doc = get_owned_document(db, student, document_id)
    embedder = embedding_service or get_embedding_service()
    store = vector_store or get_vector_store()

    chunk_ids = [
        row[0]
        for row in db.query(DocumentChunk.id).filter(DocumentChunk.document_id == doc.id).all()
    ]
    removed_vectors = 0
    if chunk_ids:
        removed_vectors = store.remove_chunk_ids(
            db=db,
            student_id=student.id,
            chunk_ids=chunk_ids,
            embedding_model=embedder.model_name,
        )

    # Redact historical citation excerpts referencing this document
    citations = (
        db.query(MessageCitation)
        .filter(MessageCitation.document_id == doc.id)
        .all()
    )
    redacted_count = 0
    for cit in citations:
        cit.source_deleted = True
        cit.excerpt = "[Source document deleted by student]"
        cit.document_id = None
        cit.chunk_id = None
        redacted_count += 1

    storage_root = Path(upload_base_dir or settings.resolve_upload_dir())
    file_path = resolve_student_upload_path(storage_root, student.id, doc.storage_filename)
    doc_title = doc.title

    from backend.services.resource_service import scrub_deleted_document_from_phase4

    scrub_deleted_document_from_phase4(db, student.id, doc.id)
    db.delete(doc)
    db.commit()

    if file_path.exists():
        try:
            file_path.unlink()
        except OSError:
            pass

    return DocumentDeleteResponse(
        message=f"Deleted study material '{doc_title}'.",
        document_id=document_id,
        removed_vectors=removed_vectors,
        redacted_citations=redacted_count,
        warning=(
            "Previously generated AI chat responses stored in existing conversations may retain "
            "summarized explanations derived from this material unless you also delete those conversations."
        ),
    )
