"""HTTP client utilities for communicating with the FastAPI backend."""

import os
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

DEFAULT_BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 5.0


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
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        try:
            payload = response.json()
            if not isinstance(payload, dict):
                payload = {"data": payload}
        except ValueError:
            payload = {"raw": response.text}

        error_msg = None if response.ok else _extract_error_detail(payload, response.status_code)
        return {
            "reachable": True,
            "ok": response.ok,
            "status_code": response.status_code,
            "data": payload,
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
