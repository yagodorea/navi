"""Pydantic models for ApiKey entity."""

from typing import List, Optional

from pydantic import BaseModel, Field


class ApiKeyCreate(BaseModel):
    """Request to create an API key."""
    user_id: str = Field(..., description="User ID the key belongs to")
    org_id: str = Field(..., description="Organization ID the key belongs to")
    permissions: List[str] = Field(default_factory=list, description="List of permissions")
    name: Optional[str] = Field(None, description="Human-readable name for the key")
    rate_limit: int = Field(100, description="Requests per minute allowed")


class ApiKeyResponse(BaseModel):
    """API key response (excludes sensitive value)."""
    id: str = Field(..., description="Unique identifier (UUID)")
    user_id: str = Field(..., description="User ID the key belongs to")
    org_id: str = Field(..., description="Organization ID the key belongs to")
    permissions: List[str] = Field(default_factory=list, description="List of permissions")
    created_at: float = Field(..., description="Creation timestamp (Unix epoch)")
    name: Optional[str] = Field(None, description="Human-readable name for the key")
    rate_limit: int = Field(100, description="Requests per minute allowed")


class ApiKeyCreated(ApiKeyResponse):
    """API key creation response (includes the key value once)."""
    value: str = Field(..., description="API key value (only shown once)")


class ApiKey(BaseModel):
    """API key entity (internal)."""
    id: str = Field(..., description="Unique identifier (UUID)")
    value_hash: str = Field(..., description="SHA256 hash of the API key value")
    user_id: str = Field(..., description="User ID the key belongs to")
    org_id: str = Field(..., description="Organization ID the key belongs to")
    permissions: List[str] = Field(default_factory=list, description="List of permissions")
    created_at: float = Field(..., description="Creation timestamp (Unix epoch)")
    name: Optional[str] = Field(None, description="Human-readable name for the key")
    rate_limit: int = Field(100, description="Requests per minute allowed")
