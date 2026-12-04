"""Per-student isolated FAISS vector store (IndexIDMap2 over IndexFlatIP) with JSON metadata."""

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import faiss
import numpy as np
from sqlalchemy.orm import Session

from backend.config import get_settings
from backend.models.document import Document
from backend.models.document_chunk import DocumentChunk
from backend.models.vector_index import VectorIndexMetadata
from backend.services.embedding_service import (
    EXPECTED_EMBEDDING_DIMENSION,
    EmbeddingService,
    get_embedding_service,
)


class VectorStoreError(Exception):
    """Raised when FAISS index operations cannot preserve consistency."""


class StudentVectorStore:
    """Manages per-student FAISS indexes safely in single-worker mode without pickle."""

    def __init__(self, base_dir: str | Path | None = None, dimension: int = EXPECTED_EMBEDDING_DIMENSION) -> None:
        settings = get_settings()
        self.base_dir = Path(base_dir or settings.resolve_faiss_dir()).resolve()
        self.dimension = dimension
        self._locks_guard = threading.Lock()
        self._student_locks: dict[int, threading.RLock] = {}

    def _get_student_lock(self, student_id: int) -> threading.RLock:
        """Return a dedicated reentrant lock for a single student's FAISS index."""
        with self._locks_guard:
            lock = self._student_locks.get(student_id)
            if lock is None:
                lock = threading.RLock()
                self._student_locks[student_id] = lock
            return lock

    def _student_dir(self, student_id: int) -> Path:
        root = self.base_dir.resolve()
        student_dir = (root / f"student_{student_id}").resolve()
        if os.path.commonpath([str(root), str(student_dir)]) != str(root):
            raise VectorStoreError("Invalid student vector store directory.")
        student_dir.mkdir(parents=True, exist_ok=True)
        return student_dir

    def _index_path(self, student_id: int) -> Path:
        return self._student_dir(student_id) / "index.faiss"

    def _metadata_path(self, student_id: int) -> Path:
        return self._student_dir(student_id) / "metadata.json"

    def _new_empty_index(self) -> faiss.IndexIDMap2:
        flat = faiss.IndexFlatIP(self.dimension)
        return faiss.IndexIDMap2(flat)

    def _load_or_create_unlocked(self, student_id: int) -> tuple[faiss.IndexIDMap2, dict[str, Any]]:
        index_file = self._index_path(student_id)
        meta_file = self._metadata_path(student_id)
        if index_file.exists():
            try:
                loaded = faiss.read_index(str(index_file))
                if not isinstance(loaded, faiss.IndexIDMap2) and not isinstance(loaded, faiss.IndexIDMap):
                    raise VectorStoreError("Existing FAISS index is not ID-mapped.")
                if loaded.d != self.dimension:
                    raise VectorStoreError(
                        f"FAISS dimension mismatch ({loaded.d} != {self.dimension})."
                    )
                meta = {}
                if meta_file.exists():
                    meta = json.loads(meta_file.read_text(encoding="utf-8"))
                return loaded, meta
            except Exception as exc:
                raise VectorStoreError(f"Corrupt or incompatible FAISS index: {exc}") from exc

        return self._new_empty_index(), {"student_id": student_id, "chunks": {}}

    def _save_atomic_unlocked(
        self,
        student_id: int,
        index: faiss.Index,
        meta: dict[str, Any],
    ) -> None:
        index_file = self._index_path(student_id)
        meta_file = self._metadata_path(student_id)
        tmp_index = index_file.with_suffix(".faiss.tmp")
        tmp_meta = meta_file.with_suffix(".json.tmp")

        faiss.write_index(index, str(tmp_index))
        tmp_meta.write_text(json.dumps(meta, indent=2), encoding="utf-8")

        os.replace(tmp_index, index_file)
        os.replace(tmp_meta, meta_file)

    def _upsert_db_metadata(
        self,
        db: Session,
        student_id: int,
        vector_count: int,
        embedding_model: str,
        sync_status: str = "ready",
        last_error: str | None = None,
        rebuilt: bool = False,
    ) -> VectorIndexMetadata:
        record = (
            db.query(VectorIndexMetadata)
            .filter(VectorIndexMetadata.student_id == student_id)
            .first()
        )
        now = datetime.now(timezone.utc)
        if record is None:
            record = VectorIndexMetadata(
                student_id=student_id,
                embedding_model=embedding_model,
                embedding_dimension=self.dimension,
                vector_count=vector_count,
                index_version=1,
                sync_status=sync_status,
                last_error=last_error,
                last_rebuilt_at=now if rebuilt else None,
            )
            db.add(record)
        else:
            record.embedding_model = embedding_model
            record.embedding_dimension = self.dimension
            record.vector_count = vector_count
            record.sync_status = sync_status
            record.last_error = last_error
            if rebuilt:
                record.index_version += 1
                record.last_rebuilt_at = now
        db.flush()
        return record

    def add_chunk_vectors(
        self,
        db: Session,
        student_id: int,
        chunk_ids: list[int],
        document_id: int,
        vectors: np.ndarray,
        embedding_model: str,
    ) -> int:
        """Add or replace vectors keyed by PostgreSQL DocumentChunk.id in the student's FAISS index."""
        if not chunk_ids:
            return 0
        if len(chunk_ids) != len(vectors):
            raise VectorStoreError("Mismatch between chunk_ids count and embedding vectors count.")

        ids_array = np.asarray(chunk_ids, dtype=np.int64)
        vecs_array = np.ascontiguousarray(vectors, dtype=np.float32)

        with self._get_student_lock(student_id):
            try:
                index, meta = self._load_or_create_unlocked(student_id)
            except VectorStoreError:
                # Recover cleanly before inserting if index file was corrupt
                self.rebuild_student_index(db=db, student_id=student_id)
                index, meta = self._load_or_create_unlocked(student_id)

            # Prevent duplicate ID insertion if reprocessing
            if index.ntotal > 0:
                index.remove_ids(ids_array)
            index.add_with_ids(vecs_array, ids_array)

            chunks_map = meta.setdefault("chunks", {})
            for cid in chunk_ids:
                chunks_map[str(cid)] = {"document_id": document_id}
            meta["student_id"] = student_id
            meta["embedding_model"] = embedding_model
            meta["dimension"] = self.dimension
            meta["vector_count"] = int(index.ntotal)
            meta["updated_at"] = datetime.now(timezone.utc).isoformat()

            self._save_atomic_unlocked(student_id, index, meta)
            self._upsert_db_metadata(
                db=db,
                student_id=student_id,
                vector_count=int(index.ntotal),
                embedding_model=embedding_model,
                sync_status="ready",
            )
            return int(index.ntotal)

    def remove_chunk_ids(
        self,
        db: Session,
        student_id: int,
        chunk_ids: list[int],
        embedding_model: str,
    ) -> int:
        """Remove deleted chunk vectors from the student's FAISS index atomically."""
        if not chunk_ids:
            return 0
        ids_array = np.asarray(chunk_ids, dtype=np.int64)

        with self._get_student_lock(student_id):
            index_file = self._index_path(student_id)
            if not index_file.exists():
                return 0
            try:
                index, meta = self._load_or_create_unlocked(student_id)
                removed = int(index.remove_ids(ids_array))
                chunks_map = meta.setdefault("chunks", {})
                for cid in chunk_ids:
                    chunks_map.pop(str(cid), None)
                meta["vector_count"] = int(index.ntotal)
                meta["updated_at"] = datetime.now(timezone.utc).isoformat()
                self._save_atomic_unlocked(student_id, index, meta)
                self._upsert_db_metadata(
                    db=db,
                    student_id=student_id,
                    vector_count=int(index.ntotal),
                    embedding_model=embedding_model,
                    sync_status="ready",
                )
                return removed
            except VectorStoreError:
                # Fall back to full PostgreSQL rebuild minus deleted IDs if index was corrupt
                self.rebuild_student_index(db=db, student_id=student_id, exclude_chunk_ids=set(chunk_ids))
                return len(chunk_ids)

    def search_student_index(
        self,
        db: Session,
        student_id: int,
        query_vector: np.ndarray,
        top_k: int,
        allowed_doc_ids: set[int] | None = None,
    ) -> list[tuple[int, float]]:
        """Search only the authenticated student's FAISS index, recovering automatically if missing/corrupt."""
        q_vec = np.ascontiguousarray(query_vector.reshape(1, self.dimension), dtype=np.float32)

        with self._get_student_lock(student_id):
            index_file = self._index_path(student_id)
            if not index_file.exists():
                indexed_chunk_exists = (
                    db.query(DocumentChunk.id)
                    .join(Document, Document.id == DocumentChunk.document_id)
                    .filter(
                        Document.student_id == student_id,
                        Document.status == "Indexed",
                    )
                    .first()
                )
                if not indexed_chunk_exists:
                    return []
                self.rebuild_student_index(db=db, student_id=student_id)

            try:
                index, meta = self._load_or_create_unlocked(student_id)
            except VectorStoreError:
                self.rebuild_student_index(db=db, student_id=student_id)
                index, meta = self._load_or_create_unlocked(student_id)

            if index.ntotal == 0:
                return []

            # When scoping to specific document(s), scan up to ntotal so relevant scoped chunks are never missed.
            search_k = int(index.ntotal) if allowed_doc_ids else min(int(index.ntotal), max(top_k, 10))

            scores, ids = index.search(q_vec, search_k)
            chunks_meta = meta.get("chunks", {})
            results: list[tuple[int, float]] = []

            for raw_id, raw_score in zip(ids[0].tolist(), scores[0].tolist()):
                if raw_id < 0:
                    continue
                if allowed_doc_ids is not None:
                    chunk_entry = chunks_meta.get(str(raw_id))
                    if chunk_entry and chunk_entry.get("document_id") not in allowed_doc_ids:
                        continue
                results.append((int(raw_id), float(raw_score)))
                if len(results) >= top_k:
                    break

            return results

    def rebuild_student_index(
        self,
        db: Session,
        student_id: int,
        embedding_service: EmbeddingService | None = None,
        exclude_chunk_ids: set[int] | None = None,
    ) -> int:
        """Rebuild a student's FAISS index deterministically from PostgreSQL Indexed documents."""
        embedder = embedding_service or get_embedding_service()
        with self._get_student_lock(student_id):
            rows = (
                db.query(DocumentChunk)
                .join(Document, Document.id == DocumentChunk.document_id)
                .filter(
                    Document.student_id == student_id,
                    Document.status == "Indexed",
                )
                .order_by(DocumentChunk.id.asc())
                .all()
            )
            if exclude_chunk_ids:
                rows = [r for r in rows if r.id not in exclude_chunk_ids]

            index = self._new_empty_index()
            chunks_map: dict[str, dict[str, int]] = {}
            if rows:
                texts = [r.chunk_text for r in rows]
                vectors = embedder.embed_passages(texts)
                chunk_ids = np.asarray([r.id for r in rows], dtype=np.int64)
                index.add_with_ids(np.ascontiguousarray(vectors, dtype=np.float32), chunk_ids)
                for r in rows:
                    chunks_map[str(r.id)] = {"document_id": r.document_id}

            meta = {
                "student_id": student_id,
                "embedding_model": embedder.model_name,
                "dimension": self.dimension,
                "vector_count": int(index.ntotal),
                "rebuilt_at": datetime.now(timezone.utc).isoformat(),
                "chunks": chunks_map,
            }
            self._save_atomic_unlocked(student_id, index, meta)
            self._upsert_db_metadata(
                db=db,
                student_id=student_id,
                vector_count=int(index.ntotal),
                embedding_model=embedder.model_name,
                sync_status="ready",
                last_error=None,
                rebuilt=True,
            )
            return int(index.ntotal)

    def get_vector_count_on_disk(self, student_id: int) -> int:
        """Read current FAISS vector count on disk without raising on missing file."""
        index_file = self._index_path(student_id)
        if not index_file.exists():
            return 0
        try:
            with self._get_student_lock(student_id):
                index = faiss.read_index(str(index_file))
                return int(index.ntotal)
        except Exception:
            return 0


_DEFAULT_VECTOR_STORE: StudentVectorStore | None = None


def get_vector_store() -> StudentVectorStore:
    """Return shared StudentVectorStore instance configured from active settings."""
    global _DEFAULT_VECTOR_STORE
    if _DEFAULT_VECTOR_STORE is None:
        _DEFAULT_VECTOR_STORE = StudentVectorStore()
    return _DEFAULT_VECTOR_STORE
