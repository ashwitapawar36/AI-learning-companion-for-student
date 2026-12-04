"""HTTP client utilities for communicating with the FastAPI backend."""

import os
from pathlib import Path
from typing import Any

import requests
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
load_dotenv(BASE_DIR / ".env", override=False)

DEFAULT_BACKEND_URL = os.getenv("BACKEND_URL", "http://127.0.0.1:8000").rstrip("/")
REQUEST_TIMEOUT_SECONDS = 3.0


def fetch_endpoint(endpoint: str, base_url: str = DEFAULT_BACKEND_URL) -> dict[str, Any]:
    """Query a backend GET endpoint and return a normalized status dictionary."""
    url = f"{base_url.rstrip('/')}/{endpoint.lstrip('/')}"
    try:
        response = requests.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        payload: dict[str, Any]
        try:
            payload = response.json()
        except ValueError:
            payload = {"raw": response.text}
        return {
            "reachable": True,
            "ok": response.ok,
            "status_code": response.status_code,
            "data": payload,
            "error": None,
        }
    except requests.ConnectionError:
        return {
            "reachable": False,
            "ok": False,
            "status_code": None,
            "data": {},
            "error": (
                f"Cannot reach backend at {base_url}. "
                "Start the FastAPI server before checking live status."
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
