"""HTTP client utilities for communicating with the FastAPI backend."""

import os
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

DEFAULT_BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 8.0


def _extract_error_detail(payload: dict[str, Any], status_code: int) -> str:
    """Format FastAPI or Pydantic error payloads into a beginner-friendly message."""
    detail = payload.get("detail")
    if isinstance(detail, str) and detail.strip():
        return detail
    if isinstance(detail, list) and detail:
        messages = []
        for item in detail:
            if isinstance(item, dict):
                loc = ".".join(str(part) for part in item.get("loc", []) if part != "body")
                msg = item.get("msg", "Invalid input")
                messages.append(f"{loc}: {msg}" if loc else msg)
        if messages:
            return "; ".join(messages)
    return f"Request failed with HTTP {status_code}."


def api_request(
    method: str,
    endpoint: str,
    token: str | None = None,
    json_body: dict[str, Any] | None = None,
    base_url: str = DEFAULT_BACKEND_URL,
    timeout: float = REQUEST_TIMEOUT_SECONDS,
) -> dict[str, Any]:
    """Send an HTTP request to FastAPI and return a normalized response dictionary."""
    url = f"{base_url.rstrip('/')}/{endpoint.lstrip('/')}"
    headers: dict[str, str] = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"

    try:
        response = requests.request(
            method=method.upper(),
            url=url,
            headers=headers,
            json=json_body,
            timeout=timeout,
        )
        try:
            raw_payload = response.json()
        except ValueError:
            raw_payload = {"raw": response.text}

        payload_dict = (
            raw_payload if isinstance(raw_payload, dict) else {"items": raw_payload}
        )
        error_msg = (
            None
            if response.ok
            else _extract_error_detail(payload_dict, response.status_code)
        )
        return {
            "reachable": True,
            "ok": response.ok,
            "status_code": response.status_code,
            "data": raw_payload,
            "error": error_msg,
        }
    except requests.ConnectionError:
        return {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": (
                f"Cannot reach backend at {base_url}. "
                "Start the FastAPI server before making requests."
            ),
        }
    except requests.Timeout:
        return {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": f"Request to {url} timed out after {REQUEST_TIMEOUT_SECONDS:.0f}s.",
        }
    except requests.RequestException as exc:
        return {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": f"HTTP request failed: {type(exc).__name__}",
        }


def fetch_endpoint(endpoint: str, base_url: str = DEFAULT_BACKEND_URL) -> dict[str, Any]:
    """Query a backend GET endpoint (preserved Phase 0 helper)."""
    return api_request("GET", endpoint, base_url=base_url)


def register_student(payload: dict[str, Any]) -> dict[str, Any]:
    """Register a new student account via POST /api/auth/register."""
    return api_request("POST", "/api/auth/register", json_body=payload)


def login_student(email: str, password: str) -> dict[str, Any]:
    """Authenticate an existing student via POST /api/auth/login."""
    return api_request(
        "POST",
        "/api/auth/login",
        json_body={"email": email, "password": password},
    )


def logout_student(token: str) -> dict[str, Any]:
    """Invalidate the active JWT via POST /api/auth/logout."""
    return api_request("POST", "/api/auth/logout", token=token)


def get_current_student(token: str) -> dict[str, Any]:
    """Fetch the logged-in student via GET /api/auth/me."""
    return api_request("GET", "/api/auth/me", token=token)


def get_student_profile(token: str) -> dict[str, Any]:
    """Fetch full student + profile details via GET /api/students/profile."""
    return api_request("GET", "/api/students/profile", token=token)


def update_student_profile(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Update student and profile details via PUT /api/students/profile."""
    return api_request("PUT", "/api/students/profile", token=token, json_body=payload)


def get_learning_profile(token: str) -> dict[str, Any]:
    """Fetch extended learning profile via GET /api/learning/profile."""
    return api_request("GET", "/api/learning/profile", token=token)


def update_learning_profile(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Update extended learning profile via PUT /api/learning/profile."""
    return api_request("PUT", "/api/learning/profile", token=token, json_body=payload)


def get_subjects(token: str) -> dict[str, Any]:
    """List active academic subjects via GET /api/subjects."""
    return api_request("GET", "/api/subjects", token=token)


def get_subject_topics(token: str, subject_id: int) -> dict[str, Any]:
    """List ordered topics and question counts via GET /api/subjects/{subject_id}/topics."""
    return api_request("GET", f"/api/subjects/{subject_id}/topics", token=token)


def start_assessment(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Start a diagnostic assessment via POST /api/assessments/start."""
    return api_request("POST", "/api/assessments/start", token=token, json_body=payload)


def get_assessment(token: str, assessment_id: int) -> dict[str, Any]:
    """Fetch an owned assessment session via GET /api/assessments/{assessment_id}."""
    return api_request("GET", f"/api/assessments/{assessment_id}", token=token)


def submit_assessment(
    token: str,
    assessment_id: int,
    answers: list[dict[str, Any]],
) -> dict[str, Any]:
    """Submit assessment answers via POST /api/assessments/{assessment_id}/submit."""
    return api_request(
        "POST",
        f"/api/assessments/{assessment_id}/submit",
        token=token,
        json_body={"answers": answers},
    )


def get_assessment_history(token: str) -> dict[str, Any]:
    """Fetch student assessment history via GET /api/assessments/history."""
    return api_request("GET", "/api/assessments/history", token=token)


def get_assessment_results(token: str, assessment_id: int) -> dict[str, Any]:
    """Fetch evaluated assessment results via GET /api/assessments/{assessment_id}/results."""
    return api_request("GET", f"/api/assessments/{assessment_id}/results", token=token)


def get_performance_overview(token: str) -> dict[str, Any]:
    """Fetch student knowledge analytics via GET /api/learning/performance."""
    return api_request("GET", "/api/learning/performance", token=token)


def get_recommendations(token: str) -> dict[str, Any]:
    """Fetch personalized recommendations via GET /api/learning/recommendations."""
    return api_request("GET", "/api/learning/recommendations", token=token)


# ---------------------------------------------------------------------------
# Phase 3: Study Materials, Conversations, AI Tutor, and Feedback API helpers
# ---------------------------------------------------------------------------


def upload_document(
    token: str,
    filename: str,
    file_bytes: bytes,
    subject_id: int,
    topic_id: int | None = None,
    title: str | None = None,
    base_url: str = DEFAULT_BACKEND_URL,
) -> dict[str, Any]:
    """Upload a study material multipart file via POST /api/documents/upload."""
    url = f"{base_url.rstrip('/')}/api/documents/upload"
    headers = {"Authorization": f"Bearer {token}"}
    form_data: dict[str, Any] = {"subject_id": str(subject_id)}
    if topic_id is not None:
        form_data["topic_id"] = str(topic_id)
    if title and title.strip():
        form_data["title"] = title.strip()

    try:
        response = requests.post(
            url,
            headers=headers,
            data=form_data,
            files={"file": (filename, file_bytes)},
            timeout=60.0,
        )
        try:
            raw_payload = response.json()
        except ValueError:
            raw_payload = {"raw": response.text}
        payload_dict = raw_payload if isinstance(raw_payload, dict) else {"items": raw_payload}
        error_msg = None if response.ok else _extract_error_detail(payload_dict, response.status_code)
        return {
            "reachable": True,
            "ok": response.ok,
            "status_code": response.status_code,
            "data": raw_payload,
            "error": error_msg,
        }
    except requests.ConnectionError:
        return {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": f"Cannot reach backend at {base_url}.",
        }
    except requests.Timeout:
        return {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": "Upload and indexing timed out after 60s.",
        }
    except requests.RequestException as exc:
        return {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": f"Upload failed: {type(exc).__name__}",
        }


def list_documents(
    token: str,
    subject_id: int | None = None,
    topic_id: int | None = None,
    status_filter: str | None = None,
) -> dict[str, Any]:
    """List uploaded study materials via GET /api/documents."""
    params: list[str] = []
    if subject_id is not None:
        params.append(f"subject_id={subject_id}")
    if topic_id is not None:
        params.append(f"topic_id={topic_id}")
    if status_filter:
        params.append(f"status_filter={status_filter}")
    query_str = f"?{'&'.join(params)}" if params else ""
    return api_request("GET", f"/api/documents{query_str}", token=token)


def get_document_preview(token: str, document_id: int, limit: int = 8) -> dict[str, Any]:
    """Fetch extracted chunk previews via GET /api/documents/{document_id}/preview."""
    return api_request("GET", f"/api/documents/{document_id}/preview?limit={limit}", token=token)


def reprocess_document(token: str, document_id: int) -> dict[str, Any]:
    """Reprocess a stored document via POST /api/documents/{document_id}/reprocess."""
    return api_request("POST", f"/api/documents/{document_id}/reprocess", token=token, timeout=60.0)


def delete_document(token: str, document_id: int) -> dict[str, Any]:
    """Delete a study material and redact citations via DELETE /api/documents/{document_id}."""
    return api_request("DELETE", f"/api/documents/{document_id}", token=token)


def get_tutor_status(token: str) -> dict[str, Any]:
    """Fetch Ollama + RAG index status via GET /api/tutor/status."""
    return api_request("GET", "/api/tutor/status", token=token)


def get_tutor_modes(token: str) -> dict[str, Any]:
    """Fetch answer/response modes via GET /api/tutor/modes."""
    return api_request("GET", "/api/tutor/modes", token=token)


def ask_tutor(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Submit a question to the AI Tutor via POST /api/tutor/ask."""
    return api_request("POST", "/api/tutor/ask", token=token, json_body=payload, timeout=135.0)


def list_conversations(token: str) -> dict[str, Any]:
    """List student conversations via GET /api/conversations."""
    return api_request("GET", "/api/conversations", token=token)


def create_conversation(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Create a conversation via POST /api/conversations."""
    return api_request("POST", "/api/conversations", token=token, json_body=payload)


def get_conversation_detail(token: str, conversation_id: int) -> dict[str, Any]:
    """Load full conversation turns via GET /api/conversations/{conversation_id}."""
    return api_request("GET", f"/api/conversations/{conversation_id}", token=token)


def update_conversation(token: str, conversation_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """Rename or update a conversation via PATCH /api/conversations/{conversation_id}."""
    return api_request("PATCH", f"/api/conversations/{conversation_id}", token=token, json_body=payload)


def delete_conversation(token: str, conversation_id: int) -> dict[str, Any]:
    """Delete a conversation via DELETE /api/conversations/{conversation_id}."""
    return api_request("DELETE", f"/api/conversations/{conversation_id}", token=token)


def submit_tutor_feedback(
    token: str,
    message_id: int,
    feedback_type: str,
    comment: str | None = None,
) -> dict[str, Any]:
    """Submit feedback on an assistant message via POST /api/tutor/messages/{message_id}/feedback."""
    body: dict[str, Any] = {"feedback_type": feedback_type}
    if comment:
        body["comment"] = comment
    return api_request("POST", f"/api/tutor/messages/{message_id}/feedback", token=token, json_body=body)


def get_tutor_interactions_summary(token: str) -> dict[str, Any]:
    """Fetch aggregated tutor learning interactions via GET /api/tutor/interactions/summary."""
    return api_request("GET", "/api/tutor/interactions/summary", token=token)


# ---------------------------------------------------------------------------
# Phase 4: Goals, Availability, Study Plans, Resources, Practice, Revision, Sessions & Reminders
# ---------------------------------------------------------------------------


def list_goals(token: str, status_filter: str | None = None) -> dict[str, Any]:
    q = f"?status_filter={status_filter}" if status_filter else ""
    return api_request("GET", f"/api/goals{q}", token=token)


def create_goal(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/goals", token=token, json_body=payload)


def update_goal(token: str, goal_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("PATCH", f"/api/goals/{goal_id}", token=token, json_body=payload)


def delete_goal(token: str, goal_id: int) -> dict[str, Any]:
    return api_request("DELETE", f"/api/goals/{goal_id}", token=token)


def get_study_availability(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/study/availability", token=token)


def update_study_availability(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("PUT", "/api/study/availability", token=token, json_body=payload)


def get_topic_priorities(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/study-plans/priorities", token=token)


def generate_study_plan(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/study-plans/generate", token=token, json_body=payload, timeout=30.0)


def list_study_plans(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/study-plans", token=token)


def get_today_study_plan(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/study-plans/today", token=token)


def get_study_plan_detail(token: str, plan_id: int) -> dict[str, Any]:
    return api_request("GET", f"/api/study-plans/{plan_id}", token=token)


def update_study_plan_activity(token: str, activity_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("PATCH", f"/api/study-plans/activities/{activity_id}", token=token, json_body=payload)


def preview_study_plan_reschedule(token: str, plan_id: int) -> dict[str, Any]:
    return api_request("POST", f"/api/study-plans/{plan_id}/reschedule", token=token)


def apply_study_plan_reschedule(token: str, plan_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("PATCH", f"/api/study-plans/{plan_id}", token=token, json_body=payload)


def delete_study_plan(token: str, plan_id: int) -> dict[str, Any]:
    return api_request("DELETE", f"/api/study-plans/{plan_id}", token=token)


def list_resources(
    token: str,
    subject_id: int | None = None,
    topic_id: int | None = None,
    difficulty: str | None = None,
    search: str | None = None,
) -> dict[str, Any]:
    params: list[str] = []
    if subject_id is not None:
        params.append(f"subject_id={subject_id}")
    if topic_id is not None:
        params.append(f"topic_id={topic_id}")
    if difficulty:
        params.append(f"difficulty={difficulty}")
    if search and search.strip():
        params.append(f"search={requests.utils.quote(search.strip())}")
    q = f"?{'&'.join(params)}" if params else ""
    return api_request("GET", f"/api/resources{q}", token=token)


def create_custom_resource(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/resources", token=token, json_body=payload)


def get_resource_recommendations(token: str, refresh: bool = False) -> dict[str, Any]:
    return api_request("GET", f"/api/resources/recommendations?refresh={'true' if refresh else 'false'}", token=token, timeout=30.0)


def list_saved_resources(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/resources/saved", token=token)


def save_resource(token: str, resource_id: int) -> dict[str, Any]:
    return api_request("POST", f"/api/resources/{resource_id}/save", token=token)


def unsave_resource(token: str, resource_id: int) -> dict[str, Any]:
    return api_request("DELETE", f"/api/resources/{resource_id}/save", token=token)


def complete_resource(token: str, resource_id: int) -> dict[str, Any]:
    return api_request("POST", f"/api/resources/{resource_id}/complete", token=token)


def generate_practice_questions(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/practice/generate", token=token, json_body=payload, timeout=135.0)


def start_practice_session(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/practice/start", token=token, json_body=payload)


def get_practice_session(token: str, session_id: int) -> dict[str, Any]:
    return api_request("GET", f"/api/practice/{session_id}", token=token)


def submit_practice_session(token: str, session_id: int, answers: list[dict[str, Any]]) -> dict[str, Any]:
    return api_request("POST", f"/api/practice/{session_id}/submit", token=token, json_body={"answers": answers})


def get_practice_results(token: str, session_id: int) -> dict[str, Any]:
    return api_request("GET", f"/api/practice/{session_id}/results", token=token)


def get_practice_history(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/practice/history", token=token)


def schedule_revision(token: str, topic_id: int) -> dict[str, Any]:
    return api_request("POST", "/api/revision/schedule", token=token, json_body={"topic_id": topic_id})


def get_due_revisions(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/revision/due", token=token)


def get_revision_history(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/revision/history", token=token)


def complete_revision(token: str, revision_id: int, rating: str, notes: str | None = None) -> dict[str, Any]:
    body: dict[str, Any] = {"rating": rating}
    if notes:
        body["notes"] = notes
    return api_request("POST", f"/api/revision/{revision_id}/complete", token=token, json_body=body)


def start_study_session(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/study-sessions/start", token=token, json_body=payload)


def pause_study_session(token: str, session_id: int) -> dict[str, Any]:
    return api_request("POST", f"/api/study-sessions/{session_id}/pause", token=token)


def resume_study_session(token: str, session_id: int) -> dict[str, Any]:
    return api_request("POST", f"/api/study-sessions/{session_id}/resume", token=token)


def complete_study_session(token: str, session_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", f"/api/study-sessions/{session_id}/complete", token=token, json_body=payload)


def log_manual_study_session(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/study-sessions/manual", token=token, json_body=payload)


def get_study_session_summary(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/study-sessions/summary", token=token)


def get_study_session_history(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/study-sessions/history", token=token)


def get_study_progress_overview(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/study/progress", token=token)


def get_reminders(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/reminders", token=token)


def update_reminder(token: str, reminder_id: int, status_val: str) -> dict[str, Any]:
    return api_request("PATCH", f"/api/reminders/{reminder_id}", token=token, json_body={"status": status_val})


def get_mentor_overview(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/mentor/overview", token=token)


def generate_mentor_summary(token: str) -> dict[str, Any]:
    return api_request("POST", "/api/mentor/summary", token=token, timeout=75.0)


def get_mentor_learning_path(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/mentor/learning-path", token=token)


def get_mentor_strategy(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/mentor/strategy", token=token)


def update_mentor_strategy(token: str, strategy_key: str) -> dict[str, Any]:
    return api_request("PUT", "/api/mentor/strategy", token=token, json_body={"strategy_key": strategy_key})


def list_mentor_checkins(token: str) -> dict[str, Any]:
    return api_request("GET", "/api/mentor/check-ins", token=token)


def create_mentor_checkin(token: str, payload: dict[str, Any]) -> dict[str, Any]:
    return api_request("POST", "/api/mentor/check-ins", token=token, json_body=payload)


def delete_mentor_checkin(token: str, checkin_id: int) -> dict[str, Any]:
    return api_request("DELETE", f"/api/mentor/check-ins/{checkin_id}", token=token)


def clear_all_mentor_checkins(token: str) -> dict[str, Any]:
    return api_request("DELETE", "/api/mentor/check-ins", token=token)


def update_mentor_recommendation(token: str, rec_id: int, status_val: str) -> dict[str, Any]:
    return api_request(
        "PATCH",
        f"/api/mentor/recommendations/{rec_id}",
        token=token,
        json_body={"status": status_val},
    )
