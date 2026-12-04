"""Idempotent seeding of genuine curated official learning resources with URL verification."""

import argparse
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from backend.database import SessionLocal  # noqa: E402
from backend.models.learning_resource import LearningResource  # noqa: E402
from backend.models.subject import Subject, Topic  # noqa: E402

CURATED_RESOURCES = [
    {
        "subject": "Python Programming",
        "topic": None,
        "title": "Python Official Tutorial — Data Structures & Comprehensions",
        "description": "Official Python 3 documentation covering lists, tuples, dictionaries, sets, and list comprehensions.",
        "resource_type": "official_docs",
        "difficulty_level": "Beginner",
        "estimated_minutes": 25,
        "source_url": "https://docs.python.org/3/tutorial/datastructures.html",
    },
    {
        "subject": "Python Programming",
        "topic": None,
        "title": "Python Official Tutorial — Classes, Inheritance & Generators",
        "description": "Official Python 3 documentation explaining class objects, namespaces, inheritance, and generator iterators.",
        "resource_type": "official_docs",
        "difficulty_level": "Intermediate",
        "estimated_minutes": 30,
        "source_url": "https://docs.python.org/3/tutorial/classes.html",
    },
    {
        "subject": "Python Programming",
        "topic": None,
        "title": "Python functools Module Reference",
        "description": "Official reference for higher-order functions, decorators (@wraps), and caching (lru_cache).",
        "resource_type": "official_docs",
        "difficulty_level": "Advanced",
        "estimated_minutes": 25,
        "source_url": "https://docs.python.org/3/library/functools.html",
    },
    {
        "subject": "Database Management Systems",
        "topic": None,
        "title": "PostgreSQL Official Docs — Transactions & ACID Basics",
        "description": "Official PostgreSQL tutorial introducing relational transactions, BEGIN/COMMIT, and rollback guarantees.",
        "resource_type": "official_docs",
        "difficulty_level": "Beginner",
        "estimated_minutes": 20,
        "source_url": "https://www.postgresql.org/docs/current/tutorial-transactions.html",
    },
    {
        "subject": "Database Management Systems",
        "topic": None,
        "title": "PostgreSQL Official Docs — Indexes & B-Tree Behavior",
        "description": "Official documentation on B-Tree indexes, equality/range queries, and multi-column indexing trade-offs.",
        "resource_type": "official_docs",
        "difficulty_level": "Intermediate",
        "estimated_minutes": 30,
        "source_url": "https://www.postgresql.org/docs/current/indexes-types.html",
    },
    {
        "subject": "Database Management Systems",
        "topic": None,
        "title": "PostgreSQL Official Docs — Constraints & Referential Integrity",
        "description": "Official documentation for check constraints, unique constraints, primary keys, and foreign keys.",
        "resource_type": "official_docs",
        "difficulty_level": "Beginner",
        "estimated_minutes": 25,
        "source_url": "https://www.postgresql.org/docs/current/ddl-constraints.html",
    },
    {
        "subject": "Mathematics",
        "topic": None,
        "title": "NumPy Linear Algebra Reference — Norms, Dot Products & Eigenvalues",
        "description": "Official NumPy documentation for vector norms, inner products, matrix products, and eigenvalues.",
        "resource_type": "official_docs",
        "difficulty_level": "Intermediate",
        "estimated_minutes": 25,
        "source_url": "https://numpy.org/doc/stable/reference/routines.linalg.html",
    },
    {
        "subject": "Mathematics",
        "topic": None,
        "title": "NumPy Absolute Beginners Guide — Vectors & Arrays",
        "description": "Beginner-friendly vector and array mathematics tutorial from the official NumPy documentation.",
        "resource_type": "study_guide",
        "difficulty_level": "Beginner",
        "estimated_minutes": 20,
        "source_url": "https://numpy.org/doc/stable/user/absolute_beginners.html",
    },
    {
        "subject": "Computer Networks",
        "topic": None,
        "title": "MDN Web Docs — An Overview of HTTP & TCP/IP Layers",
        "description": "MDN guide explaining HTTP messages, connections over TCP, TLS security, and web protocol layers.",
        "resource_type": "article",
        "difficulty_level": "Beginner",
        "estimated_minutes": 20,
        "source_url": "https://developer.mozilla.org/en-US/docs/Web/HTTP/Overview",
    },
    {
        "subject": "Computer Networks",
        "topic": None,
        "title": "IETF RFC 9293 — Transmission Control Protocol (TCP) Specification",
        "description": "Official IETF standard specification covering TCP headers, three-way handshake, and reliability.",
        "resource_type": "official_docs",
        "difficulty_level": "Advanced",
        "estimated_minutes": 40,
        "source_url": "https://www.rfc-editor.org/rfc/rfc9293",
    },
    {
        "subject": "Artificial Intelligence",
        "topic": None,
        "title": "Scikit-learn User Guide — Model Evaluation Metrics (Precision, Recall, F1)",
        "description": "Official Scikit-learn guide covering classification metrics, ROC AUC, and imbalanced datasets.",
        "resource_type": "official_docs",
        "difficulty_level": "Intermediate",
        "estimated_minutes": 25,
        "source_url": "https://scikit-learn.org/stable/modules/model_evaluation.html",
    },
    {
        "subject": "Artificial Intelligence",
        "topic": None,
        "title": "Scikit-learn User Guide — Cross-Validation & Preventing Overfitting",
        "description": "Official documentation on k-fold cross-validation, train/validation splits, and generalization.",
        "resource_type": "official_docs",
        "difficulty_level": "Beginner",
        "estimated_minutes": 20,
        "source_url": "https://scikit-learn.org/stable/modules/cross_validation.html",
    },
]


def _check_url_live(url: str) -> bool:
    """Verify official URL returns HTTP 2xx/3xx cleanly without downloading full page bodies."""
    try:
        resp = requests.head(url, allow_redirects=True, timeout=5.0, headers={"User-Agent": "Mozilla/5.0"})
        if resp.status_code < 400:
            return True
        # Some documentation CDNs disallow HEAD (405); try lightweight GET stream
        resp2 = requests.get(url, allow_redirects=True, timeout=5.0, stream=True, headers={"User-Agent": "Mozilla/5.0"})
        ok = resp2.status_code < 400
        resp2.close()
        return ok
    except Exception:
        return False


def seed_learning_resources(verify_urls: bool = True) -> tuple[int, int]:
    """Idempotently seed curated resources for all 5 subjects and verify external URLs when requested."""
    db = SessionLocal()
    inserted = 0
    verified_count = 0
    try:
        subjects = {s.name: s for s in db.query(Subject).all()}
        topics = db.query(Topic).order_by(Topic.subject_id, Topic.sequence_order).all()
        first_topic_by_subj: dict[int, int] = {}
        for t in topics:
            if t.subject_id not in first_topic_by_subj:
                first_topic_by_subj[t.subject_id] = t.id

        for item in CURATED_RESOURCES:
            subj = subjects.get(item["subject"])
            if subj is None:
                continue
            existing = (
                db.query(LearningResource)
                .filter(
                    LearningResource.subject_id == subj.id,
                    LearningResource.title == item["title"],
                    LearningResource.created_by_student_id.is_(None),
                )
                .first()
            )
            url = item["source_url"]
            is_live = _check_url_live(url) if (verify_urls and url) else False
            ver_status = "verified" if is_live else "unverified"
            ver_time = datetime.now(timezone.utc) if is_live else None
            if is_live:
                verified_count += 1

            if existing is None:
                db.add(
                    LearningResource(
                        subject_id=subj.id,
                        topic_id=first_topic_by_subj.get(subj.id),
                        created_by_student_id=None,
                        title=item["title"],
                        description=item["description"],
                        resource_type=item["resource_type"],
                        difficulty_level=item["difficulty_level"],
                        estimated_minutes=item["estimated_minutes"],
                        source_type="curated_verified",
                        source_url=url,
                        verification_status=ver_status,
                        verified_at=ver_time,
                        is_active=True,
                    )
                )
                inserted += 1
            elif verify_urls:
                existing.verification_status = ver_status
                if is_live:
                    existing.verified_at = ver_time

        db.commit()
        return inserted, verified_count
    finally:
        db.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Seed curated Phase 4 learning resources.")
    parser.add_argument("--skip-verify", action="store_true", help="Skip live HTTP verification.")
    args = parser.parse_args()
    added, verified = seed_learning_resources(verify_urls=not args.skip_verify)
    print(f"SEED_LEARNING_RESOURCES_OK: inserted={added}, verified_urls={verified}, catalog_total={len(CURATED_RESOURCES)}")
