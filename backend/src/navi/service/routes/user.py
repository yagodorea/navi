"""User route handlers."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..auth import JWTPayload, require_permission
from ..models import User, UserCreate, UserUpdate
from ..permissions import Permission

router = APIRouter()


def get_user_repo(request: Request):
    """Get user repository from app state."""
    user_repo = getattr(request.app.state, "user_repo", None)
    if user_repo is None or not user_repo.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )
    return user_repo


@router.post("/users", response_model=User)
async def create_user(
    request: Request,
    data: UserCreate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> User:
    """Create a new user."""
    user_repo = get_user_repo(request)
    return await user_repo.create(data)


@router.get("/users", response_model=List[User])
async def list_users(
    request: Request,
    org_id: Optional[str] = Query(None, description="Filter by organization ID"),
    include_api_keys: bool = Query(False, description="Include API keys for each user"),
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> List[User]:
    """List users, optionally filtered by organization."""
    user_repo = get_user_repo(request)
    users = await user_repo.list(org_id=org_id, limit=limit, skip=skip)

    # Optionally include API keys for each user
    if include_api_keys:
        api_key_repo = getattr(request.app.state, "api_key_repo", None)
        if api_key_repo and api_key_repo.enabled:
            for user in users:
                api_keys = await api_key_repo.list(user_id=user.id)
                # Convert ApiKey objects to dicts, excluding sensitive value_hash
                user.api_keys = [
                    {
                        "id": key.id,
                        "name": key.name,
                        "permissions": key.permissions,
                        "rate_limit": key.rate_limit,
                        "created_at": key.created_at,
                    }
                    for key in api_keys
                ]

    return users


@router.get("/users/{user_id}", response_model=User)
async def get_user(
    request: Request,
    user_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> User:
    """Get user by ID."""
    user_repo = get_user_repo(request)
    user = await user_repo.get(user_id)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.put("/users/{user_id}", response_model=User)
async def update_user(
    request: Request,
    user_id: str,
    data: UserUpdate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> User:
    """Update a user."""
    user_repo = get_user_repo(request)
    user = await user_repo.update(user_id, data)
    if user is None:
        raise HTTPException(status_code=404, detail="User not found")
    return user


@router.delete("/users/{user_id}")
async def delete_user(
    request: Request,
    user_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> dict:
    """Delete a user."""
    user_repo = get_user_repo(request)
    deleted = await user_repo.delete(user_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="User not found")
    return {"deleted": True, "id": user_id}
