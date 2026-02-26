"""FastAPI route handlers for service mode."""

from fastapi import APIRouter

from .auth import router as auth_router
from .health import router as health_router
from .session import router as session_router
from .organization import router as organization_router
from .user import router as user_router
from .api_key import router as api_key_router
from .position import router as position_router

# Create combined router
router = APIRouter()

# Include all sub-routers
router.include_router(auth_router, tags=["auth"])
router.include_router(health_router, tags=["health"])
router.include_router(session_router, tags=["sessions"])
router.include_router(organization_router, tags=["organizations"])
router.include_router(user_router, tags=["users"])
router.include_router(api_key_router, tags=["api-keys"])
router.include_router(position_router, tags=["positions"])

__all__ = ["router"]
