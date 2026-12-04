"""FastAPI application entry point."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, status
from fastapi.responses import JSONResponse

from backend.config import get_settings
from backend.database import check_database_connection, init_db
from backend.routers import (
    assessments_router,
    auth_router,
    conversations_router,
    documents_router,
    learning_router,
    students_router,
    subjects_router,
    tutor_router,
    goals_router,
    study_plans_router,
    resources_router,
    practice_router,
    revision_router,
    study_sessions_router,
    reminders_router,
    mentor_router,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    """Initialize database tables idempotently on server startup."""
    try:
        init_db()
        logger.info("Database schema verified on startup.")
    except Exception as exc:
        logger.warning("Skipping automatic schema initialization: %s", type(exc).__name__)
    yield


app = FastAPI(
    title=settings.app_name,
    description="Backend API for the AI Learning Companion for Students.",
    version="0.3.0",
    lifespan=lifespan,
)

app.include_router(auth_router)
app.include_router(students_router)
app.include_router(subjects_router)
app.include_router(assessments_router)
app.include_router(learning_router)
app.include_router(documents_router)
app.include_router(conversations_router)
app.include_router(tutor_router)
app.include_router(goals_router)
app.include_router(study_plans_router)
app.include_router(resources_router)
app.include_router(practice_router)
app.include_router(revision_router)
app.include_router(study_sessions_router)
app.include_router(reminders_router)
app.include_router(mentor_router)


@app.get("/", tags=["System"])
def read_root() -> dict[str, str]:
    """Return basic application metadata and status."""
    current_settings = get_settings()
    return {
        "application": current_settings.app_name,
        "environment": current_settings.app_env,
        "status": "running",
        "phase": "Phase 0",
    }


@app.get("/health", tags=["Health"])
def health_check() -> dict[str, str]:
    """Confirm that the FastAPI backend process is responsive."""
    current_settings = get_settings()
    return {
        "status": "ok",
        "service": "backend",
        "application": current_settings.app_name,
    }


@app.get("/health/database", tags=["Health"])
def database_health_check() -> JSONResponse:
    """Run a lightweight database connectivity check without exposing credentials."""
    is_connected, message = check_database_connection()
    if is_connected:
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={
                "status": "ok",
                "database": "connected",
                "detail": message,
            },
        )

    logger.warning("Database health endpoint reported unavailable state.")
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={
            "status": "error",
            "database": "unavailable",
            "detail": message,
        },
    )
