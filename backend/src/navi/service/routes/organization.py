"""Organization route handlers."""

from typing import List

from fastapi import APIRouter, Depends, HTTPException, Query, Request

from ..auth import JWTPayload, require_permission
from ..models import Organization, OrganizationCreate, OrganizationUpdate, TeamCreate
from ..permissions import Permission

router = APIRouter()


def get_org_repo(request: Request):
    """Get organization repository from app state."""
    org_repo = getattr(request.app.state, "org_repo", None)
    if org_repo is None or not org_repo.enabled:
        raise HTTPException(
            status_code=501, detail="Supabase persistence is not enabled"
        )
    return org_repo


@router.post("/organizations", response_model=Organization)
async def create_organization(
    request: Request,
    data: OrganizationCreate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Organization:
    """Create a new organization."""
    org_repo = get_org_repo(request)
    return await org_repo.create(data)


@router.get("/organizations", response_model=List[Organization])
async def list_organizations(
    request: Request,
    limit: int = Query(100, ge=1, le=1000),
    skip: int = Query(0, ge=0),
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> List[Organization]:
    """List all organizations."""
    org_repo = get_org_repo(request)
    return await org_repo.list(limit=limit, skip=skip)


@router.get("/organizations/{org_id}", response_model=Organization)
async def get_organization(
    request: Request,
    org_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Organization:
    """Get organization by ID."""
    org_repo = get_org_repo(request)
    org = await org_repo.get(org_id)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.put("/organizations/{org_id}", response_model=Organization)
async def update_organization(
    request: Request,
    org_id: str,
    data: OrganizationUpdate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Organization:
    """Update an organization."""
    org_repo = get_org_repo(request)
    org = await org_repo.update(org_id, data)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.delete("/organizations/{org_id}")
async def delete_organization(
    request: Request,
    org_id: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> dict:
    """Delete an organization."""
    org_repo = get_org_repo(request)
    deleted = await org_repo.delete(org_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Organization not found")
    return {"deleted": True, "id": org_id}


@router.post("/organizations/{org_id}/teams", response_model=Organization)
async def add_team(
    request: Request,
    org_id: str,
    data: TeamCreate,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Organization:
    """Add a team to an organization."""
    org_repo = get_org_repo(request)
    org = await org_repo.add_team(org_id, data)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org


@router.delete("/organizations/{org_id}/teams/{team_name}", response_model=Organization)
async def remove_team(
    request: Request,
    org_id: str,
    team_name: str,
    jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT)),
) -> Organization:
    """Remove a team from an organization."""
    org_repo = get_org_repo(request)
    org = await org_repo.remove_team(org_id, team_name)
    if org is None:
        raise HTTPException(status_code=404, detail="Organization not found")
    return org
