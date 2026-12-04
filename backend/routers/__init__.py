"""FastAPI routers package."""

from backend.routers.auth import router as auth_router
from backend.routers.assessments import router as assessments_router
from backend.routers.learning import router as learning_router
from backend.routers.students import router as students_router
from backend.routers.subjects import router as subjects_router

__all__ = [
    "assessments_router",
    "auth_router",
    "learning_router",
    "students_router",
    "subjects_router",
]
