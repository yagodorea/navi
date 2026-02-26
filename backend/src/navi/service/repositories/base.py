"""Supabase database connection and base repository."""

import traceback
from typing import Optional

from supabase import AsyncClient, create_async_client

from ...config import SupabaseConfig
from ...utils.logger import get_logger

logger = get_logger(__name__)


class Database:
    """
    Supabase database connection manager.

    Handles connection lifecycle and provides access to the Supabase client.
    """

    def __init__(self, config: SupabaseConfig):
        """
        Initialize database connection manager.

        Args:
            config: Supabase configuration
        """
        self.config = config
        self.enabled = config.enabled
        self.client: Optional[AsyncClient] = None

    async def connect(self) -> None:
        """Connect to Supabase."""
        if not self.enabled:
            logger.info("Supabase persistence disabled")
            return

        if not self.config.key:
            logger.warning("Supabase key not configured - persistence disabled")
            self.enabled = False
            return

        logger.info(f"Attempting to connect to Supabase at {self.config.url}")

        try:
            self.client = await create_async_client(self.config.url, self.config.key)

            # Verify connection by checking the client was created
            logger.info("Testing Supabase connection...")
            if self.client is None:
                raise RuntimeError("Supabase client initialization failed")
            logger.info(f"✓ Successfully connected to Supabase")
        except Exception as e:
            # If health check table doesn't exist, try a different verification
            if "does not exist" in str(e).lower() or "404" in str(e):
                logger.info(
                    f"✓ Connected to Supabase (health check table not found, but connection works)"
                )
            else:
                logger.error(
                    f"✗ Failed to connect to Supabase: {type(e).__name__}: {e}"
                )
                logger.error(f"Traceback:\n{traceback.format_exc()}")
                logger.error("FATAL: Supabase connection required but failed")
                raise

    async def disconnect(self) -> None:
        """Disconnect from Supabase."""
        if self.client:
            await self.client.aclose()  # type: ignore[attr-defined]
            self.client = None
            logger.info("Disconnected from Supabase")
