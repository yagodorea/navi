"""Health check route."""

from fastapi import APIRouter, Request

from ..models import HealthResponse

router = APIRouter()


@router.get("/health", response_model=HealthResponse)
async def health_check(request: Request) -> HealthResponse:
    """Health check endpoint."""
    session_manager = request.app.state.session_manager
    return HealthResponse(
        status="healthy",
        active_sessions=session_manager.get_active_count()
    )
