"""CLI script to deterministically rebuild per-student FAISS indexes from PostgreSQL."""

import argparse
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import SessionLocal  # noqa: E402
from backend.models.document import Document  # noqa: E402
from backend.services.vector_store_service import get_vector_store  # noqa: E402


def main() -> int:
    """Rebuild one student's or all students' FAISS vector indexes from PostgreSQL."""
    parser = argparse.ArgumentParser(
        description="Rebuild per-student FAISS vector indexes from PostgreSQL document_chunks."
    )
    parser.add_argument(
        "--student-id",
        type=int,
        default=None,
        help="Optional student ID to rebuild. Omit to rebuild all students with indexed documents.",
    )
    args = parser.parse_args()

    store = get_vector_store()
    db = SessionLocal()
    try:
        if args.student_id is not None:
            student_ids = [args.student_id]
        else:
            rows = db.query(Document.student_id).distinct().order_by(Document.student_id.asc()).all()
            student_ids = [r[0] for r in rows]

        if not student_ids:
            print("No student documents found in PostgreSQL. Nothing to rebuild.")
            return 0

        for sid in student_ids:
            count = store.rebuild_student_index(db=db, student_id=sid)
            db.commit()
            print(f"Rebuilt student_id={sid} FAISS index: {count} vectors indexed.")
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
