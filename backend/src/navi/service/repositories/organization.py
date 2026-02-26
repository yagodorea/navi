"""Organization repository for database operations."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from supabase import AsyncClient

from ..models.organization import (
    Organization,
    OrganizationCreate,
    OrganizationUpdate,
    Team,
    TeamCreate,
)
from ...utils.logger import get_logger

logger = get_logger(__name__)


class OrganizationRepository:
    """Repository for organization CRUD operations."""

    def __init__(self, client: Optional[AsyncClient]):
        """
        Initialize organization repository.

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

    async def _get_teams(self, org_id: str) -> List[Team]:
        """Get all teams for an organization."""
        if self.client is None:
            return []

        result = await self.client.table("teams").select("*").eq("org_id", org_id).execute()

        teams = []
        for doc in result.data or []:
            teams.append(
                Team(
                    id=doc["id"],
                    name=doc["name"],
                    org_id=doc["org_id"],
                )
            )
        return teams

    async def create(self, data: OrganizationCreate) -> Organization:
        """Create a new organization."""
        if self.client is None:
            raise RuntimeError("Supabase is not enabled")

        org_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        doc = {
            "id": org_id,
            "name": data.name,
            "size": data.size,
            "website": data.website,
            "created_at": now.isoformat(),
        }

        await self.client.table("organizations").insert(doc).execute()
        logger.info(f"Created organization: {org_id}")

        return Organization(
            id=org_id,
            name=data.name,
            size=data.size,
            website=data.website,
            teams=[],
            created_at=now.timestamp(),
        )

    async def get(self, org_id: str) -> Optional[Organization]:
        """Get organization by ID with its teams."""
        if self.client is None:
            return None

        result = await self.client.table("organizations").select("*").eq("id", org_id).execute()

        if not result.data or len(result.data) == 0:
            return None

        doc = result.data[0]
        teams = await self._get_teams(org_id)

        return Organization(
            id=doc["id"],
            name=doc["name"],
            size=doc.get("size"),
            website=doc.get("website"),
            teams=teams,
            created_at=self._parse_timestamp(doc["created_at"]),
        )

    async def list(self, limit: int = 100, skip: int = 0) -> List[Organization]:
        """List all organizations with their teams."""
        if self.client is None:
            return []

        result = (
            await self.client.table("organizations")
            .select("*")
            .order("created_at", desc=True)
            .range(skip, skip + limit - 1)
            .execute()
        )

        organizations = []
        for doc in result.data or []:
            teams = await self._get_teams(doc["id"])
            organizations.append(
                Organization(
                    id=doc["id"],
                    name=doc["name"],
                    size=doc.get("size"),
                    website=doc.get("website"),
                    teams=teams,
                    created_at=self._parse_timestamp(doc["created_at"]),
                )
            )
        return organizations

    async def update(
        self, org_id: str, data: OrganizationUpdate
    ) -> Optional[Organization]:
        """Update an organization."""
        if self.client is None:
            return None

        update_data = {k: v for k, v in data.model_dump().items() if v is not None}
        if not update_data:
            return await self.get(org_id)

        result = (
            await self.client.table("organizations")
            .update(update_data)
            .eq("id", org_id)
            .execute()
        )

        if not result.data or len(result.data) == 0:
            return None

        return await self.get(org_id)

    async def delete(self, org_id: str) -> bool:
        """Delete an organization (teams are cascade deleted)."""
        if self.client is None:
            return False

        result = (
            await self.client.table("organizations")
            .delete()
            .eq("id", org_id)
            .execute()
        )

        if result.data and len(result.data) > 0:
            logger.info(f"Deleted organization: {org_id}")
            return True
        return False

    async def add_team(self, org_id: str, data: TeamCreate) -> Optional[Organization]:
        """Add a team to an organization."""
        if self.client is None:
            return None

        # Check if organization exists
        org = await self.get(org_id)
        if org is None:
            return None

        team_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        team_doc = {
            "id": team_id,
            "org_id": org_id,
            "name": data.name,
            "created_at": now.isoformat(),
        }

        await self.client.table("teams").insert(team_doc).execute()
        logger.info(f"Added team '{data.name}' to organization: {org_id}")

        return await self.get(org_id)

    async def remove_team(self, org_id: str, team_name: str) -> Optional[Organization]:
        """Remove a team from an organization by name."""
        if self.client is None:
            return None

        # Check if organization exists
        org = await self.get(org_id)
        if org is None:
            return None

        result = (
            await self.client.table("teams")
            .delete()
            .eq("org_id", org_id)
            .eq("name", team_name)
            .execute()
        )

        if result.data and len(result.data) > 0:
            logger.info(f"Removed team '{team_name}' from organization: {org_id}")

        return await self.get(org_id)
