"""Phase 4 isolated tests for Security, Cross-Student Isolation, Study Timer, Abandonment, and Reminders."""

from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base, get_db
from backend.main import app
from backend.models.student import Student
from backend.models.study_session import StudySession
from backend.models.subject import Subject, Topic


@pytest.fixture()
def sec_env(tmp_path: Path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'p4_sec.db'}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    db = TestingSession()
    subj = Subject(name="Computer Networks", description="CN")
    db.add(subj)
    db.flush()
    top = Topic(subject_id=subj.id, name="TCP/IP", description="Transport layer")
    db.add(top)
    db.commit()
    ids = {"subject_id": subj.id, "topic_id": top.id}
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
            "full_name": "Security Student",
            "email": email,
            "password": "Password123!",
            "academic_level": "Undergraduate - Year 2",
            "course_or_stream": "Computer Science",
            "learning_preferences": {},
        },
    )
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email": email, "password": "Password123!"}).json()["access_token"]


def test_unauthenticated_and_revoked_token_rejected_across_phase4(sec_env) -> None:
    client = sec_env["client"]
    protected_gets = [
        "/api/goals",
        "/api/study/availability",
        "/api/study-plans",
        "/api/study-plans/today",
        "/api/resources",
        "/api/resources/recommendations",
        "/api/resources/saved",
        "/api/practice/history",
        "/api/revision/due",
        "/api/revision/upcoming",
        "/api/revision/history",
        "/api/study-sessions/summary",
        "/api/study-sessions/history",
        "/api/study/progress",
        "/api/reminders",
    ]
    for path in protected_gets:
        assert client.get(path).status_code == 401

    tok = _reg_login(client, "revoke4@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}
    assert client.get("/api/study/progress", headers=hdr).status_code == 200

    # Logout revokes JWT immediately
    assert client.post("/api/auth/logout", headers=hdr).status_code == 200
    for path in ["/api/goals", "/api/study-plans", "/api/revision/due", "/api/reminders"]:
        assert client.get(path, headers=hdr).status_code == 401


def test_cross_student_403_isolation_across_phase4_endpoints(sec_env) -> None:
    client = sec_env["client"]
    tok1 = _reg_login(client, "owner4@example.com")
    tok2 = _reg_login(client, "other4@example.com")
    h1 = {"Authorization": f"Bearer {tok1}"}
    h2 = {"Authorization": f"Bearer {tok2}"}

    # Owner creates goal, plan, revision, timer, reminder
    g = client.post(
        "/api/goals",
        headers=h1,
        json={"title": "Private Goal", "category": "complete_topic", "subject_id": sec_env["subject_id"]},
    ).json()
    gid = g["id"]

    plan = client.post(
        "/api/study-plans/generate",
        headers=h1,
        json={"title": "Private Plan", "plan_type": "daily", "subject_ids": [sec_env["subject_id"]]},
    ).json()
    pid = plan["id"]
    aid = plan["activities"][0]["id"]

    rev = client.post(
        "/api/revision/schedule",
        headers=h1,
        json={"topic_id": sec_env["topic_id"]},
    ).json()
    rid = rev["id"]

    sess = client.post(
        "/api/study-sessions/start",
        headers=h1,
        json={"subject_id": sec_env["subject_id"], "topic_id": sec_env["topic_id"], "planned_minutes": 25},
    ).json()
    sid = sess["id"]

    rem_list = client.get("/api/reminders", headers=h1).json()["reminders"]
    rem_id = rem_list[0]["id"]

    # Second student receives 403 across every single resource ID
    assert client.patch(f"/api/goals/{gid}", headers=h2, json={"title": "Hacked"}).status_code == 403
    assert client.delete(f"/api/goals/{gid}", headers=h2).status_code == 403
    assert client.get(f"/api/study-plans/{pid}", headers=h2).status_code == 403
    assert client.patch(f"/api/study-plans/activities/{aid}", headers=h2, json={"status": "completed"}).status_code == 403
    assert client.post(f"/api/study-plans/{pid}/reschedule", headers=h2).status_code == 403
    assert client.post(f"/api/revision/{rid}/complete", headers=h2, json={"rating": "Good"}).status_code == 403
    assert client.post(f"/api/study-sessions/{sid}/pause", headers=h2).status_code == 403
    assert client.post(f"/api/study-sessions/{sid}/complete", headers=h2, json={}).status_code == 403
    assert client.patch(f"/api/reminders/{rem_id}", headers=h2, json={"status": "dismissed"}).status_code == 403


def test_study_timer_concurrent_guard_manual_log_abandonment_and_reminders(sec_env) -> None:
    client = sec_env["client"]
    tok = _reg_login(client, "timer1@example.com")
    hdr = {"Authorization": f"Bearer {tok}"}

    # Start timer #1 -> second concurrent active timer blocked with 409
    s1 = client.post(
        "/api/study-sessions/start",
        headers=hdr,
        json={"subject_id": sec_env["subject_id"], "topic_id": sec_env["topic_id"], "planned_minutes": 25},
    )
    assert s1.status_code == 201
    sid1 = s1.json()["id"]

    s2 = client.post(
        "/api/study-sessions/start",
        headers=hdr,
        json={"subject_id": sec_env["subject_id"], "planned_minutes": 25},
    )
    assert s2.status_code == 409

    # Pause -> Resume -> Complete with confirmed_minutes=20
    assert client.post(f"/api/study-sessions/{sid1}/pause", headers=hdr).json()["status"] == "paused"
    assert client.post(f"/api/study-sessions/{sid1}/resume", headers=hdr).json()["status"] == "active"
    comp = client.post(
        f"/api/study-sessions/{sid1}/complete",
        headers=hdr,
        json={"confirmed_minutes": 20, "mark_activity_completed": False},
    )
    assert comp.status_code == 200
    assert comp.json()["entry_mode"] == "timer"
    assert comp.json()["duration_minutes"] == 20

    # Manual session tracked separately from timer minutes
    man = client.post(
        "/api/study-sessions/manual",
        headers=hdr,
        json={"subject_id": sec_env["subject_id"], "duration_minutes": 35, "notes": "Textbook problems"},
    )
    assert man.status_code == 201
    assert man.json()["entry_mode"] == "manual"

    summary = client.get("/api/study-sessions/summary", headers=hdr).json()
    assert summary["today_timer_minutes"] == 20
    assert summary["today_manual_minutes"] == 35
    assert summary["today_confirmed_minutes"] == 55

    # Stale abandoned timer (>4h without heartbeat) must NOT inflate confirmed minutes!
    db = sec_env["session_factory"]()
    try:
        st = db.query(Student).filter(Student.email == "timer1@example.com").one()
        stale_dt = datetime.now(timezone.utc) - timedelta(hours=6)
        db.add(
            StudySession(
                student_id=st.id,
                subject_id=sec_env["subject_id"],
                entry_mode="timer",
                status="active",
                started_at=stale_dt,
                last_resumed_at=stale_dt,
                last_heartbeat_at=stale_dt,
                accumulated_seconds=0,
                duration_minutes=0,
                was_confirmed=False,
            )
        )
        db.commit()
    finally:
        db.close()

    summary2 = client.get("/api/study-sessions/summary", headers=hdr).json()
    assert summary2["abandoned_sessions_count"] == 1
    assert summary2["today_confirmed_minutes"] == 55

    # Reminders deduplicate & honor dismissed status persistently across syncs
    r1 = client.get("/api/reminders", headers=hdr).json()
    assert "not sent when closed" in r1["in_app_only_notice"]
    keys = [x["dedup_key"] for x in r1["reminders"]]
    assert len(keys) == len(set(keys))
    if r1["reminders"]:
        target_rem = r1["reminders"][0]
        client.patch(f"/api/reminders/{target_rem['id']}", headers=hdr, json={"status": "dismissed"})
        r2 = client.get("/api/reminders", headers=hdr).json()
        assert all(x["id"] != target_rem["id"] for x in r2["reminders"])
