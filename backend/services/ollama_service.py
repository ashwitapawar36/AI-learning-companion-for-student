"""Local Ollama inference client with CPU concurrency guard, timeout handling, and health checks."""

import threading
import time
from dataclasses import dataclass
from typing import Any

import httpx

from backend.config import get_settings

# Serialize local CPU LLM inference so concurrent requests do not exhaust RAM or thrash threads.
_OLLAMA_INFERENCE_SEMAPHORE = threading.BoundedSemaphore(value=1)


@dataclass
class OllamaGenerationResult:
    """Outcome of a single local Ollama /api/chat generation attempt."""

    status: str  # completed | ollama_unavailable | timeout | error
    content: str
    model_name: str
    latency_ms: int
    error_detail: str | None = None


def check_ollama_health(timeout_seconds: float = 3.0) -> tuple[bool, bool, str]:
    """Check whether local Ollama is reachable and the configured model is installed."""
    settings = get_settings()
    base = settings.ollama_base_url.rstrip("/")
    configured = settings.ollama_model
    try:
        resp = httpx.get(f"{base}/api/tags", timeout=timeout_seconds)
        resp.raise_for_status()
        payload = resp.json()
        models = [m.get("name", "") for m in payload.get("models", []) if isinstance(m, dict)]
        available = configured in models or any(
            name.split(":")[0] == configured.split(":")[0] for name in models
        )
        if available:
            return True, True, f"Ollama online with model '{configured}' ready."
        return (
            True,
            False,
            f"Ollama is running, but configured model '{configured}' was not found in /api/tags.",
        )
    except Exception as exc:
        return (
            False,
            False,
            f"Local Ollama server at {base} is currently unreachable ({type(exc).__name__}).",
        )


def generate_chat_completion(
    messages: list[dict[str, str]],
    model_name: str | None = None,
    timeout_seconds: float | None = None,
    temperature: float | None = None,
    max_output_tokens: int | None = None,
    context_window: int | None = None,
) -> OllamaGenerationResult:
    """Execute bounded single-worker local Ollama /api/chat generation with graceful errors."""
    settings = get_settings()
    base = settings.ollama_base_url.rstrip("/")
    model = model_name or settings.ollama_model
    timeout = timeout_seconds or settings.ollama_tutor_timeout_seconds
    temp = settings.ollama_temperature if temperature is None else temperature
    num_predict = max_output_tokens or settings.ollama_max_output_tokens
    num_ctx = context_window or settings.ollama_context_window

    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "stream": False,
        "keep_alive": settings.ollama_keep_alive,
        "options": {
            "temperature": temp,
            "num_predict": num_predict,
            "num_ctx": num_ctx,
        },
    }

    acquired = _OLLAMA_INFERENCE_SEMAPHORE.acquire(timeout=min(30.0, timeout))
    if not acquired:
        return OllamaGenerationResult(
            status="timeout",
            content="",
            model_name=model,
            latency_ms=0,
            error_detail="Local AI tutor queue is busy serving another request. Please retry shortly.",
        )

    start = time.perf_counter()
    try:
        resp = httpx.post(
            f"{base}/api/chat",
            json=payload,
            timeout=httpx.Timeout(timeout, connect=5.0),
        )
        resp.raise_for_status()
        data = resp.json()
        text = ((data.get("message") or {}).get("content") or "").strip()
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        if not text:
            return OllamaGenerationResult(
                status="error",
                content="",
                model_name=model,
                latency_ms=elapsed_ms,
                error_detail="Ollama returned an empty response.",
            )
        return OllamaGenerationResult(
            status="completed",
            content=text,
            model_name=model,
            latency_ms=elapsed_ms,
        )
    except httpx.TimeoutException:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return OllamaGenerationResult(
            status="timeout",
            content="",
            model_name=model,
            latency_ms=elapsed_ms,
            error_detail=f"Local model timed out after {int(timeout)}s.",
        )
    except (httpx.ConnectError, httpx.NetworkError) as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return OllamaGenerationResult(
            status="ollama_unavailable",
            content="",
            model_name=model,
            latency_ms=elapsed_ms,
            error_detail=f"Unable to connect to local Ollama server: {exc}",
        )
    except httpx.HTTPStatusError as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        status_code = exc.response.status_code if exc.response is not None else "unknown"
        gen_status = "ollama_unavailable" if status_code in (404, 502, 503) else "error"
        return OllamaGenerationResult(
            status=gen_status,
            content="",
            model_name=model,
            latency_ms=elapsed_ms,
            error_detail=f"Ollama HTTP {status_code} error.",
        )
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        return OllamaGenerationResult(
            status="error",
            content="",
            model_name=model,
            latency_ms=elapsed_ms,
            error_detail=f"Unexpected Ollama error: {exc}",
        )
    finally:
        _OLLAMA_INFERENCE_SEMAPHORE.release()
