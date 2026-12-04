"""Idempotent CLI script to seed demonstration subjects, topics, and question bank."""

import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.database import SessionLocal, init_db
from backend.services.subject_service import seed_demonstration_data


def main() -> None:
    """Seed demonstration academic content safely into the configured database."""
    init_db()
    with SessionLocal() as db:
        summary = seed_demonstration_data(db)
    print("Seed completed successfully:")
    for key, value in summary.items():
        print(f"  {key}: {value}")


if __name__ == "__main__":
    main()
