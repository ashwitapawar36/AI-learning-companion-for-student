"""FastAPI routers package."""

from backend.routers.assessments import router as assessments_router
from backend.routers.auth import router as auth_router
from backend.routers.conversations import router as conversations_router
from backend.routers.documents import router as documents_router
from backend.routers.goals import router as goals_router
from backend.routers.learning import router as learning_router
from backend.routers.mentor import router as mentor_router
from backend.routers.practice import router as practice_router
from backend.routers.reminders import router as reminders_router
from backend.routers.resources import router as resources_router
from backend.routers.revision import router as revision_router
from backend.routers.students import router as students_router
from backend.routers.study_plans import router as study_plans_router
from backend.routers.study_sessions import router as study_sessions_router
from backend.routers.subjects import router as subjects_router
from backend.routers.tutor import router as tutor_router

__all__ = [
    "assessments_router",
    "auth_router",
    "conversations_router",
    "documents_router",
    "goals_router",
    "learning_router",
    "mentor_router",
    "practice_router",
    "reminders_router",
    "resources_router",
    "revision_router",
    "students_router",
    "study_plans_router",
    "study_sessions_router",
    "subjects_router",
    "tutor_router",
]
