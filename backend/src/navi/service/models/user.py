"""Pydantic models for User entity."""

from typing import Any, List, Optional

from pydantic import BaseModel, Field


class UserOrganization(BaseModel):
    """Embedded organization info in User."""
    id: str = Field(..., description="Organization ID")
    name: str = Field(..., description="Organization name")


class UserTeam(BaseModel):
    """Embedded team info in User."""
    id: str = Field(..., description="Team ID")
    name: str = Field(..., description="Team name")


class UserCreate(BaseModel):
    """Request to create a user."""
    name: str = Field(..., description="User name")
    email: str = Field(..., description="User email address")
    org_id: str = Field(..., description="Organization ID the user belongs to")
    team_id: Optional[str] = Field(None, description="Team name within the organization")


class UserUpdate(BaseModel):
    """Request to update a user."""
    name: Optional[str] = Field(None, description="User name")
    email: Optional[str] = Field(None, description="User email address")
    org_id: Optional[str] = Field(None, description="Organization ID")
    team_id: Optional[str] = Field(None, description="Team name within the organization")


class User(BaseModel):
    """User entity."""
    id: str = Field(..., description="Unique identifier (UUID)")
    name: str = Field(..., description="User name")
    email: str = Field(..., description="User email address")
    org_id: str = Field(..., description="Organization ID the user belongs to")
    team_id: Optional[str] = Field(None, description="Team ID within the organization")
    organization: Optional[UserOrganization] = Field(None, description="Organization details")
    team: Optional[UserTeam] = Field(None, description="Team details")
    created_at: float = Field(..., description="Creation timestamp (Unix epoch)")
    api_keys: Optional[List[Any]] = Field(None, description="API keys belonging to this user (when include_api_keys=true)")
