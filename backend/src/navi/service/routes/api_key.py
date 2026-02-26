"""API key route handlers."""

from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..auth import JWTPayload, require_permission
from ..models import ApiKeyCreate, ApiKeyCreated, ApiKeyResponse
from ..permissions import Permission

router = APIRouter()


def get_api_key_repo(request: Request):
    """Get API key repository from app state."""
    api_key_repo = getattr(request.app.state, "api_key_repo", None)
    if api_key_repo is None or not api_key_repo.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )
    return api_key_repo


@router.post("/api-keys", response_model=ApiKeyCreated)
async def create_api_key(
    request: Request,
    data: ApiKeyCreate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> ApiKeyCreated:
    """Create a new API key. The key value is only returned once."""
    api_key_repo = get_api_key_repo(request)
    api_key, plaintext_value = await api_key_repo.create(data)
    await request.app.state.reload_api_keys(request.app)
    return ApiKeyCreated(
        id=api_key.id,
        value=plaintext_value,
        user_id=api_key.user_id,
        org_id=api_key.org_id,
        permissions=api_key.permissions,
        created_at=api_key.created_at,
        name=api_key.name,
        rate_limit=api_key.rate_limit,
    )


@router.get("/api-keys", response_model=List[ApiKeyResponse])
async def list_api_keys(
    request: Request,
    org_id: Optional[str] = Query(None, description="Filter by organization ID"),
    user_id: Optional[str] = Query(None, description="Filter by user ID"),
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> List[ApiKeyResponse]:
    """List API keys, optionally filtered by organization or user."""
    api_key_repo = get_api_key_repo(request)
    keys = await api_key_repo.list(
        org_id=org_id, user_id=user_id, limit=limit, skip=skip
    )
    return [
        ApiKeyResponse(
            id=k.id,
            user_id=k.user_id,
            org_id=k.org_id,
            permissions=k.permissions,
            created_at=k.created_at,
            name=k.name,
            rate_limit=k.rate_limit,
        )
        for k in keys
    ]


@router.get("/api-keys/{key_id}", response_model=ApiKeyResponse)
async def get_api_key(
    request: Request,
    key_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> ApiKeyResponse:
    """Get API key by ID."""
    api_key_repo = get_api_key_repo(request)
    key = await api_key_repo.get(key_id)
    if key is None:
        raise HTTPException(status_code=404, detail="API key not found")
    return ApiKeyResponse(
        id=key.id,
        user_id=key.user_id,
        org_id=key.org_id,
        permissions=key.permissions,
        created_at=key.created_at,
        name=key.name,
        rate_limit=key.rate_limit,
    )


@router.delete("/api-keys/{key_id}")
async def delete_api_key(
    request: Request,
    key_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS)),
) -> dict:
    """Delete (revoke) an API key."""
    api_key_repo = get_api_key_repo(request)
    deleted = await api_key_repo.delete(key_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="API key not found")
    await request.app.state.reload_api_keys(request.app)
    return {"deleted": True, "id": key_id}
