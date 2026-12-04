"""FastAPI routers package."""

from backend.routers.auth import router as auth_router
from backend.routers.students import router as students_router

__all__ = ["auth_router", "students_router"]
