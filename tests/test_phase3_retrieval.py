"""Phase 3 isolated tests for scoped RAG retrieval, threshold gating, follow-ups, and isolation."""

from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.config import get_settings
from backend.database import Base
from backend.models.student import Student, StudentProfile
from backend.models.subject import Subject, Topic
from backend.services.document_service import upload_and_ingest_document
from backend.services.embedding_service import get_embedding_service
from backend.services.retrieval_service import retrieve_relevant_chunks
from backend.services.vector_store_service import StudentVectorStore


@pytest.fixture()
def retrieval_ctx(tmp_path: Path):
    """Create isolated DB + FAISS vector store populated with two students and multi-subject docs."""
    db_file = tmp_path / "retrieval.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = Session()
    embedder = get_embedding_service()
    store = StudentVectorStore(base_dir=tmp_path / "faiss")
    upload_dir = tmp_path / "uploads"

    s1 = Student(
        full_name="Alice",
        email="alice@example.com",
        hashed_password="x",
        academic_level="Undergraduate",
        course_or_stream="CS",
        learning_preferences={},
    )
    s2 = Student(
        full_name="Bob",
        email="bob@example.com",
        hashed_password="x",
        academic_level="Undergraduate",
        course_or_stream="CS",
        learning_preferences={},
    )
    db.add_all([s1, s2])
    db.flush()
    db.add_all([StudentProfile(student_id=s1.id), StudentProfile(student_id=s2.id)])

    subj_py = Subject(name="Python Programming", description="Python")
    subj_net = Subject(name="Computer Networks", description="Networks")
    db.add_all([subj_py, subj_net])
    db.flush()
    topic_dec = Topic(subject_id=subj_py.id, name="Decorators", description="Wrappers")
    topic_tcp = Topic(subject_id=subj_net.id, name="TCP Handshake", description="SYN ACK")
    db.add_all([topic_dec, topic_tcp])
    db.commit()

    doc_py = upload_and_ingest_document(
        db=db,
        student=s1,
        raw_filename="py.txt",
        content=(
            b"Python decorators wrap functions cleanly and preserve metadata via functools.wraps.\n\n"
            b"Generators compute sequences lazily using yield in O(1) auxiliary memory."
        ),
        subject_id=subj_py.id,
        topic_id=topic_dec.id,
        title="Alice Python Notes",
        upload_base_dir=upload_dir,
        embedding_service=embedder,
        vector_store=store,
    )
    doc_net = upload_and_ingest_document(
        db=db,
        student=s1,
        raw_filename="net.txt",
        content=(
            b"The TCP three-way handshake uses SYN, SYN-ACK, and ACK packets to synchronize sequence numbers."
        ),
        subject_id=subj_net.id,
        topic_id=topic_tcp.id,
        title="Alice Networks Notes",
        upload_base_dir=upload_dir,
        embedding_service=embedder,
        vector_store=store,
    )
    upload_and_ingest_document(
        db=db,
        student=s2,
        raw_filename="bob_secret.txt",
        content=b"Bob's private notes contain confidential code SECRET_778899 on decorators.",
        subject_id=subj_py.id,
        topic_id=topic_dec.id,
        title="Bob Secret Doc",
        upload_base_dir=upload_dir,
        embedding_service=embedder,
        vector_store=store,
    )

    try:
        yield {
            "db": db,
            "alice": s1,
            "bob": s2,
            "subj_py": subj_py.id,
            "subj_net": subj_net.id,
            "topic_dec": topic_dec.id,
            "doc_py": doc_py.id,
            "doc_net": doc_net.id,
            "embedder": embedder,
            "store": store,
        }
    finally:
        db.close()
        engine.dispose()


def test_scoped_retrieval_and_cross_student_isolation(retrieval_ctx) -> None:
    ctx = retrieval_ctx

    # Scoped to Python doc only -> must return only Alice's Python notes
    res_py = retrieve_relevant_chunks(
        db=ctx["db"],
        student=ctx["alice"],
        question="How does functools.wraps work in decorators?",
        document_ids=[ctx["doc_py"]],
        embedding_service=ctx["embedder"],
        vector_store=ctx["store"],
    )
    assert not res_py.insufficient_evidence
    assert all(c["document_title"] == "Alice Python Notes" for c in res_py.chunks)
    assert "SECRET_778899" not in " ".join(c["chunk_text"] for c in res_py.chunks)

    # Scoped to Networks subject -> must return Networks notes
    res_net = retrieve_relevant_chunks(
        db=ctx["db"],
        student=ctx["alice"],
        question="What packets are sent in connection establishment?",
        subject_id=ctx["subj_net"],
        embedding_service=ctx["embedder"],
        vector_store=ctx["store"],
    )
    assert not res_net.insufficient_evidence
    assert res_net.chunks[0]["document_title"] == "Alice Networks Notes"


def test_threshold_insufficient_evidence_and_followup_context(retrieval_ctx) -> None:
    ctx = retrieval_ctx
    settings = get_settings()
    orig = settings.rag_min_similarity_threshold
    try:
        # Strict high threshold triggers insufficient evidence on unrelated topic
        settings.rag_min_similarity_threshold = 0.72
        res_ood = retrieve_relevant_chunks(
            db=ctx["db"],
            student=ctx["alice"],
            question="What caused the 1789 French Revolution?",
            embedding_service=ctx["embedder"],
            vector_store=ctx["store"],
        )
        assert res_ood.insufficient_evidence is True
        assert res_ood.chunks == []
    finally:
        settings.rag_min_similarity_threshold = orig

    # Follow-up coreference contextualization enriches short ambiguous prompt
    res_follow = retrieve_relevant_chunks(
        db=ctx["db"],
        student=ctx["alice"],
        question="Give me its memory benefit.",
        recent_user_messages=["Explain Python generators and yield"],
        embedding_service=ctx["embedder"],
        vector_store=ctx["store"],
    )
    assert "Explain Python generators" in res_follow.search_query_used
    assert not res_follow.insufficient_evidence
