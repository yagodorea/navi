"""ApiKey repository for database operations."""

import hashlib
import secrets
import uuid
from datetime import datetime, timezone
from typing import List, Optional

from supabase import AsyncClient

from ..models.api_key import ApiKey, ApiKeyCreate
from ...utils.logger import get_logger

logger = get_logger(__name__)


def hash_api_key(key: str) -> str:
    """Hash an API key using SHA256."""
    return hashlib.sha256(key.encode()).hexdigest()


class ApiKeyRepository:
    """Repository for API key CRUD operations."""

    def __init__(self, client: Optional[AsyncClient]):
        """
        Initialize API key repository.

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

    def _doc_to_api_key(self, doc: dict) -> ApiKey:
        """Convert database document to ApiKey model."""
        return ApiKey(
            id=doc["id"],
            value_hash=doc["value_hash"],
            user_id=doc["user_id"],
            org_id=doc["org_id"],
            permissions=doc.get("permissions", []),
            created_at=self._parse_timestamp(doc["created_at"]),
            name=doc.get("name"),
            rate_limit=doc.get("rate_limit", 100),
        )

    async def create(self, data: ApiKeyCreate) -> tuple[ApiKey, str]:
        """
        Create a new API key.

        Returns:
            Tuple of (ApiKey entity, plaintext key value)
        """
        if self.client is None:
            raise RuntimeError("Supabase is not enabled")

        key_id = str(uuid.uuid4())
        key_value = f"sk-{secrets.token_urlsafe(32)}"
        key_hash = hash_api_key(key_value)
        now = datetime.now(timezone.utc)

        doc = {
            "id": key_id,
            "value_hash": key_hash,
            "user_id": data.user_id,
            "org_id": data.org_id,
            "permissions": data.permissions,
            "created_at": now.isoformat(),
            "name": data.name,
            "rate_limit": data.rate_limit,
        }

        await self.client.table("api_keys").insert(doc).execute()
        logger.info(f"Created API key: {key_id}")

        # Return entity and plaintext value (only time value is visible)
        api_key = ApiKey(
            id=key_id,
            value_hash=key_hash,
            user_id=data.user_id,
            org_id=data.org_id,
            permissions=data.permissions,
            created_at=now.timestamp(),
            name=data.name,
            rate_limit=data.rate_limit,
        )
        return api_key, key_value

    async def get(self, key_id: str) -> Optional[ApiKey]:
        """Get API key by ID."""
        if self.client is None:
            return None

        result = (
            await self.client.table("api_keys").select("*").eq("id", key_id).execute()
        )

        if result.data and len(result.data) > 0:
            return self._doc_to_api_key(result.data[0])
        return None

    async def list(
        self,
        org_id: Optional[str] = None,
        user_id: Optional[str] = None,
        limit: int = 100,
        skip: int = 0,
    ) -> List[ApiKey]:
        """List API keys, optionally filtered by organization or user."""
        if self.client is None:
            return []

        query = self.client.table("api_keys").select("*")

        if org_id:
            query = query.eq("org_id", org_id)
        if user_id:
            query = query.eq("user_id", user_id)

        result = (
            await query.order("created_at", desc=True)
            .range(skip, skip + limit - 1)
            .execute()
        )

        return [self._doc_to_api_key(doc) for doc in result.data or []]

    async def list_all(self) -> List[ApiKey]:
        """List all API keys without pagination."""
        if self.client is None:
            return []

        result = await self.client.table("api_keys").select("*").execute()
        return [self._doc_to_api_key(doc) for doc in result.data or []]

    async def delete(self, key_id: str) -> bool:
        """Delete (revoke) an API key."""
        if self.client is None:
            return False

        result = await self.client.table("api_keys").delete().eq("id", key_id).execute()

        if result.data and len(result.data) > 0:
            logger.info(f"Deleted API key: {key_id}")
            return True
        return False
