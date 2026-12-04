"""Cached CPU SentenceTransformer embedding service for BAAI/bge-small-en-v1.5."""

import os
import threading
from functools import lru_cache
from typing import TYPE_CHECKING, Any

import numpy as np

from backend.config import get_settings

if TYPE_CHECKING:
    from sentence_transformers import SentenceTransformer

BGE_QUERY_INSTRUCTION = "Represent this sentence for searching relevant passages: "
EXPECTED_EMBEDDING_DIMENSION = 384
MAX_BGE_SEQUENCE_LENGTH = 512

_MODEL_LOAD_LOCK = threading.Lock()


class EmbeddingServiceError(Exception):
    """Raised when local embedding generation fails or mismatches model dimensions."""


@lru_cache(maxsize=2)
def _load_sentence_transformer(model_name: str) -> "SentenceTransformer":
    """Load SentenceTransformer once on CPU, preferring offline local cache first."""
    from sentence_transformers import SentenceTransformer

    with _MODEL_LOAD_LOCK:
        try:
            model = SentenceTransformer(
                model_name,
                device="cpu",
                local_files_only=True,
            )
        except Exception:
            os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
            model = SentenceTransformer(
                model_name,
                device="cpu",
                local_files_only=False,
            )
        model.max_seq_length = MAX_BGE_SEQUENCE_LENGTH
        return model


class EmbeddingService:
    """Provides CPU embeddings and tokenizer access aligned with BAAI/bge-small-en-v1.5."""

    def __init__(self, model_name: str | None = None, batch_size: int | None = None) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.embedding_model
        self.batch_size = batch_size or settings.embedding_batch_size
        self.dimension = EXPECTED_EMBEDDING_DIMENSION

    def get_model(self) -> Any:
        """Return cached CPU SentenceTransformer instance."""
        model = _load_sentence_transformer(self.model_name)
        dim = model.get_sentence_embedding_dimension()
        if dim != EXPECTED_EMBEDDING_DIMENSION:
            raise EmbeddingServiceError(
                f"Expected {EXPECTED_EMBEDDING_DIMENSION}-dim embeddings for {self.model_name}, got {dim}."
            )
        self.dimension = int(dim)
        return model

    def get_tokenizer(self) -> Any:
        """Return the underlying HuggingFace tokenizer for exact chunk token counting."""
        model = self.get_model()
        return model.tokenizer

    def count_tokens(self, text: str) -> int:
        """Count non-special BGE tokens safely without triggering 512-token truncation warnings."""
        if not text:
            return 0
        tokenizer = self.get_tokenizer()
        token_ids = tokenizer.encode(text, add_special_tokens=False, truncation=False)
        return len(token_ids)

    def embed_passages(self, texts: list[str]) -> np.ndarray:
        """Encode document passages into L2-normalized float32 embeddings of shape (N, 384)."""
        if not texts:
            return np.empty((0, EXPECTED_EMBEDDING_DIMENSION), dtype=np.float32)

        model = self.get_model()
        vectors = model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        array = np.asarray(vectors, dtype=np.float32)
        if array.ndim != 2 or array.shape[1] != EXPECTED_EMBEDDING_DIMENSION:
            raise EmbeddingServiceError(
                f"Passage embedding shape mismatch: expected (*, {EXPECTED_EMBEDDING_DIMENSION}), got {array.shape}."
            )
        return array

    def embed_query(self, query: str) -> np.ndarray:
        """Encode a search query using BGE query instruction into a (384,) float32 vector."""
        cleaned = (query or "").strip()
        if not cleaned:
            raise EmbeddingServiceError("Cannot embed an empty search query.")

        model = self.get_model()
        formatted_query = f"{BGE_QUERY_INSTRUCTION}{cleaned}"
        vector = model.encode(
            [formatted_query],
            batch_size=1,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        array = np.asarray(vector, dtype=np.float32)
        if array.shape != (1, EXPECTED_EMBEDDING_DIMENSION):
            raise EmbeddingServiceError(
                f"Query embedding shape mismatch: expected (1, {EXPECTED_EMBEDDING_DIMENSION}), got {array.shape}."
            )
        return array[0]

    def is_ready(self) -> tuple[bool, int]:
        """Return (is_ready, dimension) verifying local embedding model availability."""
        try:
            model = self.get_model()
            dim = int(model.get_sentence_embedding_dimension() or EXPECTED_EMBEDDING_DIMENSION)
            return True, dim
        except Exception:
            return False, EXPECTED_EMBEDDING_DIMENSION


_DEFAULT_EMBEDDING_SERVICE = EmbeddingService()


def get_embedding_service() -> EmbeddingService:
    """Return shared EmbeddingService facade."""
    return _DEFAULT_EMBEDDING_SERVICE
