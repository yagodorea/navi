"""Pydantic models for Position entity."""

from typing import Optional

from pydantic import BaseModel, Field


class PositionCreate(BaseModel):
    """Request to create a position."""
    name: str = Field(..., description="Position name")
    description: Optional[str] = Field(None, description="Position description")
    organization_id: Optional[str] = Field(None, description="Organization ID (if scoped to org)")
    team_id: Optional[str] = Field(None, description="Team ID (if scoped to team)")


class PositionUpdate(BaseModel):
    """Request to update a position."""
    name: Optional[str] = Field(None, description="Position name")
    description: Optional[str] = Field(None, description="Position description")


class Position(BaseModel):
    """Position entity."""
    id: str = Field(..., description="Unique identifier (UUID)")
    name: str = Field(..., description="Position name")
    description: Optional[str] = Field(None, description="Position description")
    organization_id: Optional[str] = Field(None, description="Organization ID (if scoped to org)")
    team_id: Optional[str] = Field(None, description="Team ID (if scoped to team)")
    created_by: Optional[str] = Field(None, description="User ID who created this position")
    created_at: float = Field(..., description="Creation timestamp (Unix epoch)")
