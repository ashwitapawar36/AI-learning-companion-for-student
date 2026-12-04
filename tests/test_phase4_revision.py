"""Phase 4 isolated tests for Spaced Repetition Revision Scheduler and Recall Ratings."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.revision import RevisionSchedule
from backend.models.subject import Subject, Topic


@pytest.fixture()
def rev_env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p4_revision.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    subj = Subject(name="Mathematics", description="Core Math")
    db.add(subj)
    db.flush()
    topics = [
        Topic(subject_id=subj.id, name=f"Topic {i}", description=f"Desc {i}")
        for i in range(1, 8)
    ]
    db.add_all(topics)
    db.commit()
    ids = {"subject_id": subj.id, "topic_ids": [t.id for t in topics]}
    db.close()

    def override_get_db():
        s = TestingSession()
        try:
            yield s
        finally:
            s.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield {"client": client, "session_factory": TestingSession, **ids}
    app.dependency_overrides.clear()
    engine.dispose()


def _reg_login(client: TestClient, email: str) -> str:
    r = client.post(
        "/api/auth/register",
        json={
            "full_name": "Revision Student",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]


def test_spaced_repetition_transitions_again_hard_good_easy_and_duplicate_guard(rev_env) -> None:
    client = rev_env["client"]
    tok = _reg_login(client, "rev1@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    t0 = rev_env["topic_ids"][0]
    today = datetime.now(timezone.utc).date()

    # Schedule topic due today (initial interval=1d, step=0)
    sched = client.post(
        "/api/revision/schedule",
        headers=hdr,
        json={"topic_id": t0, "start_date": today.isoformat()},
    )
    assert sched.status_code == 201
    sid = sched.json()["id"]
    assert sched.json()["current_interval_days"] == 1

    # Complete with "Good" -> step 0 (1d) advances to step 1 (3d)
    r_good = client.post(
        f"/api/revision/{sid}/complete",
        headers=hdr,
        json={"rating": "Good", "notes": "Remembered formulas cleanly."},
    )
    assert r_good.status_code == 200
    assert r_good.json()["current_interval_days"] == 3
    assert r_good.json()["last_rating"] == "Good"

    # Duplicate completion on the same day / cycle -> 409 Conflict
    dup = client.post(
        f"/api/revision/{sid}/complete",
        headers=hdr,
        json={"rating": "Good"},
    )
    assert dup.status_code == 409

    # Advance simulated clock past today & due cycle, then rate "Easy" -> skips +2 (step 1 -> step 3 = 14d)
    db = rev_env["session_factory"]()
    try:
        row = db.query(RevisionSchedule).filter(RevisionSchedule.id == sid).one()
        row.last_reviewed_at = datetime.now(timezone.utc) - timedelta(days=2)
        row.next_review_date = today + timedelta(days=10)
        db.commit()
    finally:
        db.close()

    r_easy = client.post(f"/api/revision/{sid}/complete", headers=hdr, json={"rating": "Easy"})
    assert r_easy.status_code == 200
    assert r_easy.json()["current_interval_days"] == 14

    # Advance simulated day & rate "Hard" -> steps back 1 (step 3 -> step 2 = 7d)
    db = rev_env["session_factory"]()
    try:
        row = db.query(RevisionSchedule).filter(RevisionSchedule.id == sid).one()
        row.last_reviewed_at = datetime.now(timezone.utc) - timedelta(days=2)
        row.next_review_date = today + timedelta(days=20)
        db.commit()
    finally:
        db.close()

    r_hard = client.post(f"/api/revision/{sid}/complete", headers=hdr, json={"rating": "Hard"})
    assert r_hard.status_code == 200
    assert r_hard.json()["current_interval_days"] == 7

    # Advance simulated day & rate "Again" -> resets back to step 0 (1d)
    db = rev_env["session_factory"]()
    try:
        row = db.query(RevisionSchedule).filter(RevisionSchedule.id == sid).one()
        row.last_reviewed_at = datetime.now(timezone.utc) - timedelta(days=2)
        row.next_review_date = today + timedelta(days=25)
        db.commit()
    finally:
        db.close()

    r_again = client.post(f"/api/revision/{sid}/complete", headers=hdr, json={"rating": "Again"})
    assert r_again.status_code == 200
    assert r_again.json()["current_interval_days"] == 1

    # History preserves all 4 completed review entries with previous/next intervals
    hist = client.get("/api/revision/history", headers=hdr)
    assert hist.status_code == 200
    items = hist.json()
    assert len(items) == 4
    ratings_seen = {item["rating"] for item in items}
    assert ratings_seen == {"Good", "Easy", "Hard", "Again"}


def test_overdue_detection_daily_cap_and_upcoming_dashboard(rev_env) -> None:
    client = rev_env["client"]
    tok = _reg_login(client, "revcap@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    today = datetime.now(timezone.utc).date()
    for idx, tid in enumerate(rev_env["topic_ids"]):
        target_d = today - timedelta(days=3 - idx) if idx < 3 else (today if idx < 6 else today + timedelta(days=4))
        resp = client.post(
            "/api/revision/schedule",
            headers=hdr,
            json={"topic_id": tid, "start_date": target_d.isoformat()},
        )
        assert resp.status_code == 201

    due = client.get("/api/revision/due", headers=hdr)
    assert due.status_code == 200
    djson = due.json()
    assert djson["daily_limit"] == 5
    assert len(djson["overdue"]) + len(djson["due_today"]) <= 5
    assert all(item["is_overdue"] is True and item["days_overdue"] >= 1 for item in djson["overdue"])

    upcoming = client.get("/api/revision/upcoming", headers=hdr)
    assert upcoming.status_code == 200
    assert len(upcoming.json()["upcoming"]) >= 1
