"""Position repository for database operations."""

import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, cast

from supabase import AsyncClient

from ..models.position import Position, PositionCreate, PositionUpdate
from ...utils.logger import get_logger

logger = get_logger(__name__)


class PositionRepository:
    """Repository for position CRUD operations."""

    def __init__(self, client: Optional[AsyncClient]):
        """
        Initialize position repository.

        Args:
            client: Supabase async client (can be None if Supabase is disabled)
        """
        self.client = client

    @property
    def enabled(self) -> bool:
        """Check if database is available."""
        return self.client is not None

    def _parse_timestamp(self, ts: str) -> float:
        """Parse ISO timestamp to Unix timestamp."""
        return datetime.fromisoformat(ts.replace("Z", "+00:00")).timestamp()

    async def create(
        self, data: PositionCreate, created_by: Optional[str] = None
    ) -> Position:
        """Create a new position."""
        if self.client is None:
            raise RuntimeError("Supabase is not enabled")

        position_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        doc = {
            "id": position_id,
            "name": data.name,
            "description": data.description,
            "organization_id": data.organization_id,
            "team_id": data.team_id,
            "created_by": created_by,
            "created_at": now.isoformat(),
        }

        await self.client.table("positions").insert(doc).execute()
        logger.info(f"Created position: {position_id}")

        return Position(
            id=position_id,
            name=data.name,
            description=data.description,
            organization_id=data.organization_id,
            team_id=data.team_id,
            created_by=created_by,
            created_at=now.timestamp(),
        )

    async def get(self, position_id: str) -> Optional[Position]:
        """Get position by ID."""
        if self.client is None:
            return None

        result = (
            await self.client.table("positions")
            .select("*")
            .eq("id", position_id)
            .execute()
        )

        if result.data and len(result.data) > 0:
            doc = result.data[0]
            return Position(
                id=doc["id"],
                name=doc["name"],
                description=doc.get("description"),
                organization_id=doc.get("organization_id"),
                team_id=doc.get("team_id"),
                created_by=doc.get("created_by"),
                created_at=self._parse_timestamp(doc["created_at"]),
            )
        return None

    async def list(
        self, limit: int = 100, skip: int = 0, organization_id: Optional[str] = None
    ) -> List[Position]:
        """List all positions, optionally filtered by organization."""
        if self.client is None:
            return []

        query = self.client.table("positions").select("*")

        if organization_id:
            query = query.eq("organization_id", organization_id)

        result = await query.order("created_at", desc=True).range(skip, skip + limit - 1).execute()

        positions = []
        for doc in cast(List[Dict[str, Any]], result.data or []):
            positions.append(
                Position(
                    id=str(doc["id"]),
                    name=str(doc["name"]),
                    description=doc.get("description"),
                    organization_id=doc.get("organization_id"),
                    team_id=doc.get("team_id"),
                    created_by=doc.get("created_by"),
                    created_at=self._parse_timestamp(str(doc["created_at"])),
                )
            )
        return positions

    async def update(
        self, position_id: str, data: PositionUpdate
    ) -> Optional[Position]:
        """Update a position."""
        if self.client is None:
            return None

        update_data = {k: v for k, v in data.model_dump().items() if v is not None}
        if not update_data:
            return await self.get(position_id)

        result = (
            await self.client.table("positions")
            .update(update_data)
            .eq("id", position_id)
            .execute()
        )

        if not result.data or len(result.data) == 0:
            return None

        return await self.get(position_id)

    async def delete(self, position_id: str) -> bool:
        """Delete a position."""
        if self.client is None:
            return False

        result = (
            await self.client.table("positions")
            .delete()
            .eq("id", position_id)
            .execute()
        )

        if result.data and len(result.data) > 0:
            logger.info(f"Deleted position: {position_id}")
            return True
        return False
