"""Phase 3 isolated tests for document validation, PDF/DOCX/TXT ingestion, chunking, FAISS sync, and deletion."""

import io
import zipfile
from pathlib import Path

import docx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.config import get_settings
from backend.database import Base, get_db
from backend.main import app
from backend.models.conversation import ChatConversation, ChatMessage, MessageCitation
from backend.models.document import Document
from backend.models.document_chunk import DocumentChunk
from backend.models.subject import Subject, Topic
from backend.services.embedding_service import get_embedding_service
from backend.services.vector_store_service import StudentVectorStore


def _build_minimal_text_pdf(text: str) -> bytes:
    """Construct a valid single-page PDF 1.4 byte payload readable by pypdf without extra deps."""
    safe_text = text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream_body = f"BT /F1 12 Tf 72 720 Td ({safe_text}) Tj ET".encode("latin-1")
    objects = [
        b"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n",
        b"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n",
        (
            b"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
            b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >> endobj\n"
        ),
        f"4 0 obj << /Length {len(stream_body)} >> stream\n".encode("ascii")
        + stream_body
        + b"\nendstream endobj\n",
        b"5 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj\n",
    ]
    buf = io.BytesIO()
    buf.write(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(buf.tell())
        buf.write(obj)
    xref_pos = buf.tell()
    buf.write(f"xref\n0 {len(offsets)}\n".encode("ascii"))
    buf.write(b"0000000000 65535 f \n")
    for off in offsets[1:]:
        buf.write(f"{off:010d} 00000 n \n".encode("ascii"))
    buf.write(
        f"trailer << /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    return buf.getvalue()


def _build_docx_bytes(heading: str, body: str) -> bytes:
    """Create a valid Word .docx payload using python-docx."""
    doc = docx.Document()
    doc.add_heading(heading, level=1)
    doc.add_paragraph(body)
    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()


@pytest.fixture()
def phase3_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Isolated SQLite DB, private upload/FAISS directories, and seeded Subject/Topic."""
    db_file = tmp_path / "phase3_docs.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    upload_dir = tmp_path / "uploads"
    faiss_dir = tmp_path / "vector_indexes"
    upload_dir.mkdir(parents=True, exist_ok=True)
    faiss_dir.mkdir(parents=True, exist_ok=True)

    settings = get_settings()
    monkeypatch.setattr(settings, "document_storage_dir", str(upload_dir))
    monkeypatch.setattr(settings, "faiss_index_dir", str(faiss_dir))

    isolated_store = StudentVectorStore(base_dir=faiss_dir)
    monkeypatch.setattr("backend.services.vector_store_service._DEFAULT_VECTOR_STORE", isolated_store)
    monkeypatch.setattr("backend.services.document_service.get_vector_store", lambda: isolated_store)
    monkeypatch.setattr("backend.services.retrieval_service.get_vector_store", lambda: isolated_store)
    monkeypatch.setattr("backend.services.rag_service.get_vector_store", lambda: isolated_store)
    monkeypatch.setattr("backend.services.tutor_service.get_vector_store", lambda: isolated_store)

    db = TestingSession()
    subj = Subject(name="Python Programming", description="Core Python")
    db.add(subj)
    db.flush()
    topic = Topic(subject_id=subj.id, name="Decorators and Generators", description="Advanced functions")
    db.add(topic)
    db.commit()
    subject_id, topic_id = subj.id, topic.id
    db.close()

    def override_get_db():
        session = TestingSession()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield {
            "client": client,
            "session_factory": TestingSession,
            "upload_dir": upload_dir,
            "faiss_dir": faiss_dir,
            "vector_store": isolated_store,
            "subject_id": subject_id,
            "topic_id": topic_id,
        }
    app.dependency_overrides.clear()
    engine.dispose()


def _register_and_login(client: TestClient, email: str, name: str = "Phase3 Student") -> str:
    reg = client.post(
        "/api/auth/register",
        json={
            "full_name": name,
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 3",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert reg.status_code == 201
    login = client.post("/api/auth/login", json={"email": email, "password": "Password123!"})
    assert login.status_code == 200
    return login.json()["access_token"]


def test_upload_txt_pdf_docx_and_chunk_token_bounds(phase3_env) -> None:
    client = phase3_env["client"]
    token = _register_and_login(client, "docstudent@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    subj_id = phase3_env["subject_id"]
    topic_id = phase3_env["topic_id"]

    # 1. TXT upload
    txt_bytes = (
        b"# Python Decorators\n\n"
        b"Decorators wrap callables cleanly and should use functools.wraps to keep metadata intact. "
        * 12
    )
    r_txt = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(subj_id), "topic_id": str(topic_id), "title": "Python TXT Guide"},
        files={"file": ("python_notes.txt", txt_bytes, "text/plain")},
    )
    assert r_txt.status_code == 201, r_txt.text
    txt_doc = r_txt.json()
    assert txt_doc["status"] == "Indexed"
    assert txt_doc["chunk_count"] >= 1
    assert txt_doc["file_type"] == "txt"
    assert "storage_filename" not in txt_doc

    # 2. PDF upload
    pdf_bytes = _build_minimal_text_pdf(
        "Generators use yield to return items lazily with constant O(1) memory overhead."
    )
    r_pdf = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(subj_id), "title": "Generators PDF"},
        files={"file": ("generators.pdf", pdf_bytes, "application/pdf")},
    )
    assert r_pdf.status_code == 201, r_pdf.text
    pdf_doc = r_pdf.json()
    assert pdf_doc["status"] == "Indexed"
    assert pdf_doc["page_count"] == 1
    assert pdf_doc["chunk_count"] >= 1

    # 3. DOCX upload
    docx_bytes = _build_docx_bytes(
        "Closures in Python",
        "A closure remembers bindings from its enclosing lexical scope after execution finishes.",
    )
    r_docx = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(subj_id)},
        files={
            "file": (
                "closures.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert r_docx.status_code == 201, r_docx.text
    docx_doc = r_docx.json()
    assert docx_doc["status"] == "Indexed"
    assert docx_doc["chunk_count"] >= 1

    # Verify all persisted chunks stay strictly below BGE's 512 limit
    db = phase3_env["session_factory"]()
    try:
        chunks = db.query(DocumentChunk).all()
        assert len(chunks) >= 3
        for ch in chunks:
            assert 0 < ch.token_count <= 480
    finally:
        db.close()

    # Check status and preview endpoints
    st_resp = client.get(f"/api/documents/{pdf_doc['id']}/status", headers=headers)
    assert st_resp.status_code == 200
    assert st_resp.json()["status"] == "Indexed"

    prev_resp = client.get(f"/api/documents/{docx_doc['id']}/preview", headers=headers)
    assert prev_resp.status_code == 200
    assert len(prev_resp.json()["chunks"]) >= 1


def test_upload_validation_and_deduplication(phase3_env) -> None:
    client = phase3_env["client"]
    token_a = _register_and_login(client, "dedupa@example.com")
    token_b = _register_and_login(client, "dedupb@example.com")
    subj_id = phase3_env["subject_id"]

    # Unsupported extension
    bad_ext = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"subject_id": str(subj_id)},
        files={"file": ("script.py", b"print('hi')", "text/plain")},
    )
    assert bad_ext.status_code == 400

    # Empty file
    empty_resp = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"subject_id": str(subj_id)},
        files={"file": ("empty.txt", b"", "text/plain")},
    )
    assert empty_resp.status_code == 400

    # Binary bytes disguised as .txt
    bin_txt = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"subject_id": str(subj_id)},
        files={"file": ("fake.txt", b"\x00\x01\x02\x03binary", "text/plain")},
    )
    assert bin_txt.status_code == 400

    # Fake PDF header
    bad_pdf = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"subject_id": str(subj_id)},
        files={"file": ("not_a.pdf", b"plain text inside pdf", "application/pdf")},
    )
    assert bad_pdf.status_code == 400

    # Oversized file limit (>25 MB simulated via patched setting)
    settings = get_settings()
    orig_max = settings.max_upload_size_mb
    try:
        settings.max_upload_size_mb = 1
        too_big = client.post(
            "/api/documents/upload",
            headers={"Authorization": f"Bearer {token_a}"},
            data={"subject_id": str(subj_id)},
            files={"file": ("large.txt", b"a" * (1024 * 1024 + 64), "text/plain")},
        )
        assert too_big.status_code == 413
    finally:
        settings.max_upload_size_mb = orig_max

    # Duplicate upload for same student -> 409, different student -> 201
    sample_notes = b"B-Tree indexes keep search trees balanced at O(log N) lookup cost."
    first = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"subject_id": str(subj_id)},
        files={"file": ("notes.txt", sample_notes, "text/plain")},
    )
    assert first.status_code == 201

    dup = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token_a}"},
        data={"subject_id": str(subj_id)},
        files={"file": ("notes_copy.txt", sample_notes, "text/plain")},
    )
    assert dup.status_code == 409

    other_student = client.post(
        "/api/documents/upload",
        headers={"Authorization": f"Bearer {token_b}"},
        data={"subject_id": str(subj_id)},
        files={"file": ("notes.txt", sample_notes, "text/plain")},
    )
    assert other_student.status_code == 201


def test_scanned_empty_pdf_and_corrupt_docx_fail_cleanly(phase3_env) -> None:
    client = phase3_env["client"]
    token = _register_and_login(client, "ocrtest@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    subj_id = phase3_env["subject_id"]

    # Scanned image PDF (valid %PDF- header + empty text stream)
    scanned_pdf = _build_minimal_text_pdf("")
    r_scan = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(subj_id), "title": "Scanned Lecture"},
        files={"file": ("scanned.pdf", scanned_pdf, "application/pdf")},
    )
    assert r_scan.status_code == 201
    body = r_scan.json()
    assert body["status"] == "Failed"
    assert "scanned image pdf" in (body["error_message"] or "").lower()

    # Fake ZIP .docx missing word/document.xml
    fake_zip = io.BytesIO()
    with zipfile.ZipFile(fake_zip, "w") as zf:
        zf.writestr("hello.txt", "not a docx")
    r_bad_docx = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(subj_id)},
        files={"file": ("fake.docx", fake_zip.getvalue(), "application/octet-stream")},
    )
    assert r_bad_docx.status_code == 400


def test_delete_document_scrubs_vectors_disk_and_redacts_citations(phase3_env) -> None:
    client = phase3_env["client"]
    token = _register_and_login(client, "delstudent@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    subj_id = phase3_env["subject_id"]

    r_up = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(subj_id), "title": "To Be Deleted Notes"},
        files={"file": ("temp_notes.txt", b"Ephemeral notes about Merkle trees and hashing.", "text/plain")},
    )
    assert r_up.status_code == 201
    doc_id = r_up.json()["id"]

    # Attach a saved citation in PostgreSQL referencing this document & chunk
    db = phase3_env["session_factory"]()
    try:
        doc = db.query(Document).filter(Document.id == doc_id).first()
        chunk = db.query(DocumentChunk).filter(DocumentChunk.document_id == doc_id).first()
        assert doc is not None and chunk is not None
        conv = ChatConversation(student_id=doc.student_id, title="Deletion Test Chat")
        db.add(conv)
        db.flush()
        msg = ChatMessage(
            conversation_id=conv.id,
            student_id=doc.student_id,
            role="assistant",
            content="Merkle trees verify integrity [S1].",
        )
        db.add(msg)
        db.flush()
        cit = MessageCitation(
            message_id=msg.id,
            document_id=doc.id,
            chunk_id=chunk.id,
            citation_label="S1",
            document_title=doc.title,
            excerpt="Ephemeral notes about Merkle trees...",
            similarity_score=0.91,
        )
        db.add(cit)
        db.commit()
        cit_id = cit.id
        student_id = doc.student_id
        stored_path = phase3_env["upload_dir"] / f"student_{student_id}" / doc.storage_filename
        assert stored_path.exists()
    finally:
        db.close()

    # Delete document via API
    del_resp = client.delete(f"/api/documents/{doc_id}", headers=headers)
    assert del_resp.status_code == 200
    d_body = del_resp.json()
    assert d_body["removed_vectors"] >= 1
    assert d_body["redacted_citations"] == 1
    assert not stored_path.exists()
    assert phase3_env["vector_store"].get_vector_count_on_disk(student_id) == 0

    db = phase3_env["session_factory"]()
    try:
        assert db.query(Document).filter(Document.id == doc_id).first() is None
        assert db.query(DocumentChunk).filter(DocumentChunk.document_id == doc_id).count() == 0
        updated_cit = db.query(MessageCitation).filter(MessageCitation.id == cit_id).first()
        assert updated_cit is not None
        assert updated_cit.source_deleted is True
        assert updated_cit.excerpt == "[Source document deleted by student]"
    finally:
        db.close()


def test_corrupt_faiss_index_recovers_from_postgresql(phase3_env) -> None:
    client = phase3_env["client"]
    token = _register_and_login(client, "rebuild@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    subj_id = phase3_env["subject_id"]

    r_up = client.post(
        "/api/documents/upload",
        headers=headers,
        data={"subject_id": str(subj_id), "title": "Recovery Guide"},
        files={"file": ("recovery.txt", b"Write-ahead logging guarantees ACID durability on crash.", "text/plain")},
    )
    assert r_up.status_code == 201
    student_id = r_up.json()["student_id"]

    # Corrupt the FAISS index file on disk intentionally
    index_path = phase3_env["faiss_dir"] / f"student_{student_id}" / "index.faiss"
    assert index_path.exists()
    index_path.write_bytes(b"CORRUPTED_FAISS_PAYLOAD")

    # Querying via vector store must automatically rebuild from PostgreSQL
    db = phase3_env["session_factory"]()
    try:
        embedder = get_embedding_service()
        qvec = embedder.embed_query("What ensures ACID durability?")
        hits = phase3_env["vector_store"].search_student_index(
            db=db,
            student_id=student_id,
            query_vector=qvec,
            top_k=3,
        )
        db.commit()
        assert len(hits) == 1
        assert hits[0][1] > 0.3
    finally:
        db.close()
