"""User repository for database operations."""

import uuid
from datetime import datetime, timezone
from typing import List, Optional

from supabase import AsyncClient

from ..models.user import User, UserCreate, UserUpdate, UserOrganization, UserTeam
from ...utils.logger import get_logger

logger = get_logger(__name__)


class UserRepository:
    """Repository for user CRUD operations."""

    def __init__(self, client: Optional[AsyncClient]):
        """
        Initialize user repository.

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

    def _doc_to_user(self, doc: dict) -> User:
        """Convert database document to User model."""
        # Parse nested organization data if present
        organization = None
        if doc.get("organizations"):
            org_data = doc["organizations"]
            organization = UserOrganization(
                id=org_data["id"],
                name=org_data["name"],
            )

        # Parse nested team data if present
        team = None
        if doc.get("teams"):
            team_data = doc["teams"]
            team = UserTeam(
                id=team_data["id"],
                name=team_data["name"],
            )

        return User(
            id=doc["id"],
            name=doc["name"],
            email=doc["email"],
            org_id=doc["org_id"],
            team_id=doc.get("team_id"),
            organization=organization,
            team=team,
            created_at=self._parse_timestamp(doc["created_at"]),
        )

    async def create(self, data: UserCreate) -> User:
        """Create a new user."""
        if self.client is None:
            raise RuntimeError("Supabase is not enabled")

        user_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc)

        doc = {
            "id": user_id,
            "name": data.name,
            "email": data.email,
            "org_id": data.org_id,
            "team_id": data.team_id,
            "created_at": now.isoformat(),
        }

        await self.client.table("users").insert(doc).execute()
        logger.info(f"Created user: {user_id}")

        # Fetch the created user with joined organization and team data
        created_user = await self.get(user_id)
        if created_user:
            return created_user

        # Fallback if fetch fails (shouldn't happen)
        return User(
            id=user_id,
            name=data.name,
            email=data.email,
            org_id=data.org_id,
            team_id=data.team_id,
            created_at=now.timestamp(),
        )

    async def get(self, user_id: str) -> Optional[User]:
        """Get user by ID."""
        if self.client is None:
            return None

        result = await self.client.table("users").select(
            "*, organizations(id, name), teams(id, name)"
        ).eq("id", user_id).execute()

        if result.data and len(result.data) > 0:
            return self._doc_to_user(result.data[0])
        return None

    async def list(
        self, org_id: Optional[str] = None, limit: int = 100, skip: int = 0
    ) -> List[User]:
        """List users, optionally filtered by organization."""
        if self.client is None:
            return []

        query = self.client.table("users").select(
            "*, organizations(id, name), teams(id, name)"
        )

        if org_id:
            query = query.eq("org_id", org_id)

        result = (
            await query
            .order("created_at", desc=True)
            .range(skip, skip + limit - 1)
            .execute()
        )

        return [self._doc_to_user(doc) for doc in result.data or []]

    async def update(self, user_id: str, data: UserUpdate) -> Optional[User]:
        """Update a user."""
        if self.client is None:
            return None

        update_data = {k: v for k, v in data.model_dump().items() if v is not None}
        if not update_data:
            return await self.get(user_id)

        result = (
            await self.client.table("users")
            .update(update_data)
            .eq("id", user_id)
            .execute()
        )

        if not result.data or len(result.data) == 0:
            return None

        return await self.get(user_id)

    async def delete(self, user_id: str) -> bool:
        """Delete a user."""
        if self.client is None:
            return False

        result = (
            await self.client.table("users")
            .delete()
            .eq("id", user_id)
            .execute()
        )

        if result.data and len(result.data) > 0:
            logger.info(f"Deleted user: {user_id}")
            return True
        return False
