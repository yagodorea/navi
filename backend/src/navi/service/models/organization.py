"""Pydantic models for Organization and Team entities."""

from typing import List, Optional

from pydantic import BaseModel, Field


class Team(BaseModel):
    """Team belonging to an Organization."""
    id: str = Field(..., description="Unique identifier (UUID)")
    name: str = Field(..., description="Team name")
    org_id: str = Field(..., description="Organization ID this team belongs to")


class TeamCreate(BaseModel):
    """Request to add a team to an organization."""
    name: str = Field(..., description="Team name")


class OrganizationCreate(BaseModel):
    """Request to create an organization."""
    name: str = Field(..., description="Organization name")
    size: Optional[int] = Field(None, description="Number of employees")
    website: Optional[str] = Field(None, description="Organization website URL")


class OrganizationUpdate(BaseModel):
    """Request to update an organization."""
    name: Optional[str] = Field(None, description="Organization name")
    size: Optional[int] = Field(None, description="Number of employees")
    website: Optional[str] = Field(None, description="Organization website URL")


class Organization(BaseModel):
    """Organization entity."""
    id: str = Field(..., description="Unique identifier (UUID)")
    name: str = Field(..., description="Organization name")
    size: Optional[int] = Field(None, description="Number of employees")
    website: Optional[str] = Field(None, description="Organization website URL")
    teams: List[Team] = Field(default_factory=list, description="Embedded teams")
    created_at: float = Field(..., description="Creation timestamp (Unix epoch)")
