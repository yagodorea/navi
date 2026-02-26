"""Position route handlers."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..auth import JWTPayload, require_permission
from ..models import Position, PositionCreate, PositionUpdate
from ..permissions import Permission

router = APIRouter()


def get_position_repo(request: Request):
    """Get position repository from app state."""
    position_repo = getattr(request.app.state, "position_repo", None)
    if position_repo is None or not position_repo.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )
    return position_repo


@router.post("/positions", response_model=Position)
async def create_position(
    request: Request,
    data: PositionCreate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Position:
    """Create a new position."""
    position_repo = get_position_repo(request)
    return await position_repo.create(data, created_by=jwt_payload.user_id)


@router.get("/organizations/{org_id}/positions", response_model=List[Position])
async def list_organization_positions(
    request: Request,
    org_id: str,
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> List[Position]:
    """List all positions for an organization."""
    position_repo = get_position_repo(request)
    return await position_repo.list(limit=limit, skip=skip, organization_id=org_id)


@router.post("/organizations/{org_id}/positions", response_model=Position)
async def create_organization_position(
    request: Request,
    org_id: str,
    data: PositionCreate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Position:
    """Create a new position within an organization."""
    position_repo = get_position_repo(request)
    # Override organization_id to ensure it's set correctly
    data.organization_id = org_id
    return await position_repo.create(data, created_by=jwt_payload.user_id)


@router.get("/positions", response_model=List[Position])
async def list_positions(
    request: Request,
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> List[Position]:
    """List all positions."""
    position_repo = get_position_repo(request)
    return await position_repo.list(limit=limit, skip=skip)


@router.get("/positions/{position_id}", response_model=Position)
async def get_position(
    request: Request,
    position_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Position:
    """Get position by ID."""
    position_repo = get_position_repo(request)
    position = await position_repo.get(position_id)
    if position is None:
        raise HTTPException(status_code=404, detail="Position not found")
    return position


@router.put("/positions/{position_id}", response_model=Position)
async def update_position(
    request: Request,
    position_id: str,
    data: PositionUpdate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Position:
    """Update a position."""
    position_repo = get_position_repo(request)
    position = await position_repo.update(position_id, data)
    if position is None:
        raise HTTPException(status_code=404, detail="Position not found")
    return position


@router.delete("/positions/{position_id}")
async def delete_position(
    request: Request,
    position_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> dict:
    """Delete a position."""
    position_repo = get_position_repo(request)
    deleted = await position_repo.delete(position_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Position not found")
    return {"deleted": True, "id": position_id}
