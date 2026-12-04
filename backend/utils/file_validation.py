"""Secure upload validation, file-signature inspection, ZIP-bomb checks, and hashing."""

import hashlib
import io
import os
import re
import uuid
import zipfile
from dataclasses import dataclass
from pathlib import Path

from fastapi import HTTPException, status

ALLOWED_EXTENSIONS = {"pdf", "txt", "docx"}
MAX_DOCX_ARCHIVE_ENTRIES = 500
MAX_DOCX_UNCOMPRESSED_BYTES = 50 * 1024 * 1024  # 50 MB uncompressed guard against ZIP bombs
_FILENAME_SAFE_RE = re.compile(r"[^A-Za-z0-9._-]+")


@dataclass(frozen=True)
class ValidatedUpload:
    """Normalized metadata produced after validating an uploaded file's bytes."""

    original_filename: str
    storage_filename: str
    file_type: str
    file_size_bytes: int
    file_hash: str
    title: str


def sanitize_original_filename(raw_filename: str | None) -> str:
    """Return a safe display basename stripped of any client directory components."""
    base = Path(raw_filename or "study_material").name.strip()
    if not base:
        base = "study_material"
    cleaned = _FILENAME_SAFE_RE.sub("_", base).strip("._")
    return cleaned[:240] if cleaned else "study_material"


def derive_document_title(raw_title: str | None, original_filename: str) -> str:
    """Resolve a clean study material title from form input or filename."""
    if raw_title and raw_title.strip():
        return " ".join(raw_title.strip().split())[:200]
    stem = Path(original_filename).stem.replace("_", " ").replace("-", " ").strip()
    normalized = " ".join(stem.split())
    return (normalized or "Untitled Study Material")[:200]


def detect_extension(filename: str) -> str:
    """Extract lowercase extension and reject unsupported types."""
    suffix = Path(filename).suffix.lower().lstrip(".")
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unsupported file type '.{suffix or 'unknown'}'. Allowed formats: PDF, TXT, DOCX.",
        )
    return suffix


def compute_sha256(content: bytes) -> str:
    """Return lowercase SHA-256 hex digest of raw uploaded bytes."""
    return hashlib.sha256(content).hexdigest()


def _validate_pdf_signature(content: bytes) -> None:
    """Verify standard %PDF- header anywhere within the first 1024 bytes."""
    head = content[:1024]
    if b"%PDF-" not in head:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded .pdf file does not have a valid PDF file header.",
        )


def _validate_docx_archive(content: bytes) -> None:
    """Verify ZIP container signature, required DOCX XML member, and ZIP-bomb bounds."""
    if not content.startswith(b"PK\x03\x04"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded .docx file is not a valid Word OOXML archive.",
        )
    try:
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            infos = archive.infolist()
            if len(infos) > MAX_DOCX_ARCHIVE_ENTRIES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The uploaded .docx archive contains too many entries to process safely.",
                )
            total_uncompressed = 0
            names = set()
            for info in infos:
                if info.file_size < 0 or info.compress_size < 0:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid archive entry sizes inside .docx file.",
                    )
                total_uncompressed += info.file_size
                if total_uncompressed > MAX_DOCX_UNCOMPRESSED_BYTES:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="The uploaded .docx file expands beyond the safe 50 MB uncompressed limit.",
                    )
                names.add(info.filename)
            if "word/document.xml" not in names:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="The uploaded .docx file is missing word/document.xml content.",
                )
    except HTTPException:
        raise
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded .docx file is corrupted or unreadable.",
        ) from exc


def _validate_txt_bytes(content: bytes) -> None:
    """Reject binary payloads disguised as .txt and confirm valid text decoding."""
    sample = content[:8192]
    if b"\x00" in sample:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The uploaded .txt file appears to be binary data rather than plain text.",
        )
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            content.decode(encoding)
            return
        except UnicodeDecodeError:
            continue
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail="Unable to decode the uploaded .txt file as readable text.",
    )


def validate_uploaded_file(
    raw_filename: str | None,
    content: bytes,
    max_upload_size_mb: int,
    title: str | None = None,
) -> ValidatedUpload:
    """Validate upload size, extension, signature, and safety guards, returning normalized metadata."""
    original_filename = sanitize_original_filename(raw_filename)
    file_type = detect_extension(raw_filename or original_filename)

    file_size_bytes = len(content)
    if file_size_bytes == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    max_bytes = max_upload_size_mb * 1024 * 1024
    if file_size_bytes > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File size exceeds the maximum allowed limit of {max_upload_size_mb} MB.",
        )

    if file_type == "pdf":
        _validate_pdf_signature(content)
    elif file_type == "docx":
        _validate_docx_archive(content)
    elif file_type == "txt":
        _validate_txt_bytes(content)

    storage_filename = f"{uuid.uuid4().hex}.{file_type}"
    return ValidatedUpload(
        original_filename=original_filename,
        storage_filename=storage_filename,
        file_type=file_type,
        file_size_bytes=file_size_bytes,
        file_hash=compute_sha256(content),
        title=derive_document_title(title, original_filename),
    )


def resolve_student_upload_path(base_dir: str | Path, student_id: int, storage_filename: str) -> Path:
    """Resolve and verify a student's private document file path inside base_dir."""
    root = Path(base_dir).resolve()
    student_dir = (root / f"student_{student_id}").resolve()
    candidate = (student_dir / Path(storage_filename).name).resolve()
    if os.path.commonpath([str(root), str(candidate)]) != str(root):
        raise ValueError("Resolved upload path escapes storage root.")
    return candidate
