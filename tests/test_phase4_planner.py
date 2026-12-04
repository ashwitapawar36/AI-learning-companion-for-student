"""Phase 4 isolated tests for Availability, Topic Priority, Planner, Capacity, and Adaptive Rescheduling."""

from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.subject import Subject, Topic
from backend.services.topic_priority_service import safe_topological_topic_order


@pytest.fixture()
def planner_env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p4_planner.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    subj = Subject(name="DBMS", description="Database Management Systems")
    db.add(subj)
    db.flush()
    t1 = Topic(subject_id=subj.id, name="Relational Algebra", description="Foundations", sequence_order=1, difficulty_level="Beginner")
    db.add(t1)
    db.flush()
    t2 = Topic(
        subject_id=subj.id,
        name="Normalization",
        description="1NF to BCNF",
        prerequisite_topic_ids=[t1.id],
        sequence_order=2,
        difficulty_level="Intermediate",
    )
    t3 = Topic(
        subject_id=subj.id,
        name="ACID & Concurrency",
        description="Transactions",
        prerequisite_topic_ids=[t2.id],
        sequence_order=3,
        difficulty_level="Advanced",
    )
    db.add_all([t2, t3])
    db.commit()
    ids = {"subject_id": subj.id, "t1_id": t1.id, "t2_id": t2.id, "t3_id": t3.id}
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
            "full_name": "Planner Student",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 3",
            "course_or_stream": "CS",
            "learning_preferences": {},
            "daily_study_goal": 60,
        },
    )
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]


def test_topological_ordering_handles_cycles_safely() -> None:
    t1 = Topic(id=1, subject_id=1, name="A", description="A", prerequisite_topic_ids=[2], sequence_order=1)
    t2 = Topic(id=2, subject_id=1, name="B", description="B", prerequisite_topic_ids=[1, 999], sequence_order=2)
    ordered = safe_topological_topic_order([t2, t1])
    assert [t.id for t in ordered] == [1, 2]


def test_availability_sync_daily_weekly_plans_and_zero_capacity_warning(planner_env) -> None:
    client = planner_env["client"]
    tok = _reg_login(client, "plan1@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    # Initial availability inherits 60 min from student_profiles.daily_study_goal
    av0 = client.get("/api/study/availability", headers=hdr).json()
    assert av0["weekday_minutes"] == 60
    assert av0["profile_daily_study_goal"] == 60

    # Reject weekly target > max weekly capacity
    bad_av = client.put(
        "/api/study/availability",
        headers=hdr,
        json={
            "weekday_minutes": 30,
            "weekend_minutes": 30,
            "available_days": ["mon", "tue"],
            "weekly_target_minutes": 300,
        },
    )
    assert bad_av.status_code == 422

    # Valid availability update syncs student_profiles.daily_study_goal
    good_av = client.put(
        "/api/study/availability",
        headers=hdr,
        json={
            "weekday_minutes": 45,
            "weekend_minutes": 90,
            "available_days": ["mon", "tue", "wed", "thu", "fri", "sat", "sun"],
            "max_session_minutes": 30,
            "break_minutes": 5,
            "breaks_count_toward_budget": False,
            "timezone_name": "UTC",
            "exam_dates": [
                {
                    "subject_id": planner_env["subject_id"],
                    "exam_name": "DBMS Midterm",
                    "exam_date": (date.today() + timedelta(days=5)).isoformat(),
                }
            ],
        },
    )
    assert good_av.status_code == 200
    assert good_av.json()["profile_daily_study_goal"] == 45

    # Unassessed topics are never marked weak
    prios = client.get("/api/study-plans/priorities", headers=hdr).json()
    assert len(prios) == 3
    assert all(p["is_unassessed"] is True for p in prios)
    assert all("not marked weak" in p["reason"].lower() for p in prios)

    # Generate weekly plan with Ollama disabled (deterministic fallback)
    plan_r = client.post(
        "/api/study-plans/generate",
        headers=hdr,
        json={"plan_type": "weekly", "include_ai_summary": False},
    )
    assert plan_r.status_code == 201
    plan = plan_r.json()
    assert plan["explanation_source"] == "deterministic"
    acts = plan["activities"]
    assert len(acts) >= 1

    # Verify daily time budget & no duplicates/overlaps on same day
    by_day: dict[str, int] = {}
    slots_seen: set[tuple[str, int]] = set()
    for a in acts:
        d = a["scheduled_date"]
        by_day[d] = by_day.get(d, 0) + a["estimated_minutes"]
        assert (d, a["slot_order"]) not in slots_seen
        slots_seen.add((d, a["slot_order"]))
    for d_str, total_min in by_day.items():
        wd = date.fromisoformat(d_str).weekday()
        limit = 90 if wd >= 5 else 45
        assert total_min <= limit

    # Zero remaining capacity check: explicit 0m/day availability -> capacity warning & 0 overbooking
    client.put(
        "/api/study/availability",
        headers=hdr,
        json={
            "weekday_minutes": 0,
            "weekend_minutes": 0,
            "weekly_target_minutes": 0,
            "sync_profile_daily_goal": False,
        },
    )
    plan2 = client.post(
        "/api/study-plans/generate",
        headers=hdr,
        json={"plan_type": "weekly", "include_ai_summary": False},
    ).json()
    assert plan2["capacity_warning"] is not None
    assert plan2["planned_total_minutes"] == 0


def test_adaptive_rescheduling_preserves_completed_and_manual_tasks(planner_env) -> None:
    client = planner_env["client"]
    tok = _reg_login(client, "resched@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    plan = client.post(
        "/api/study-plans/generate",
        headers=hdr,
        json={
            "plan_type": "custom",
            "start_date": (date.today() - timedelta(days=2)).isoformat(),
            "end_date": (date.today() + timedelta(days=4)).isoformat(),
            "include_ai_summary": False,
        },
    ).json()
    acts = plan["activities"]
    assert len(acts) >= 3

    # Mark act[0] completed, act[1] manual edit, act[2] missed (if past/or mark missed explicitly)
    client.patch(
        f"/api/study-plans/activities/{acts[0]['id']}",
        headers=hdr,
        json={"status": "completed"},
    )
    client.patch(
        f"/api/study-plans/activities/{acts[1]['id']}",
        headers=hdr,
        json={"estimated_minutes": 20, "title": "My Custom Slot"},
    )
    client.patch(
        f"/api/study-plans/activities/{acts[2]['id']}",
        headers=hdr,
        json={"status": "missed"},
    )

    preview = client.post(f"/api/study-plans/{plan['id']}/reschedule", headers=hdr).json()
    assert preview["has_changes"] is True
    changed_ids = {c["activity_id"] for c in preview["proposed_changes"]}
    assert acts[0]["id"] not in changed_ids  # Completed preserved
    assert acts[1]["id"] not in changed_ids  # Manual edit preserved
    assert acts[2]["id"] in changed_ids      # Missed task rescheduled

    # Reject stale expected_version -> 409 Conflict
    stale = client.patch(
        f"/api/study-plans/{plan['id']}",
        headers=hdr,
        json={"action": "accept", "expected_version": 1},
    )
    assert stale.status_code == 409

    # Apply with actual base_version
    applied = client.patch(
        f"/api/study-plans/{plan['id']}",
        headers=hdr,
        json={"action": "accept", "expected_version": preview["base_version"]},
    )
    assert applied.status_code == 200
    updated_acts = {a["id"]: a for a in applied.json()["activities"]}
    assert updated_acts[acts[0]["id"]]["status"] == "completed"
    assert updated_acts[acts[1]["id"]]["is_manually_edited"] is True
    assert updated_acts[acts[2]["id"]]["status"] == "pending"
    assert date.fromisoformat(updated_acts[acts[2]["id"]]["scheduled_date"]) >= date.today()
