"""JWT token service for authentication."""

from datetime import datetime, timedelta, timezone
from typing import Optional

import jwt

from ..utils.logger import get_logger

logger = get_logger(__name__)


class JWTService:
    """Service for creating and validating JWT tokens."""

    def __init__(self, secret: str, expiry_hours: int = 24):
        """
        Initialize the JWT service.

        Args:
            secret: Secret key for signing tokens
            expiry_hours: Token expiration time in hours
        """
        self.secret = secret
        self.expiry_hours = expiry_hours

    def create_token(
        self,
        user_id: str,
        org_id: str,
        permissions: list[str],
        api_key_id: Optional[str] = None,
    ) -> str:
        """
        Create a JWT token.

        Args:
            user_id: User ID to include in token
            org_id: Organization ID to include in token
            permissions: List of permission strings
            api_key_id: Optional API key ID that was used to obtain this token

        Returns:
            Encoded JWT token string
        """
        now = datetime.now(timezone.utc)
        payload = {
            "sub": user_id,
            "org_id": org_id,
            "permissions": permissions,
            "api_key_id": api_key_id,
            "exp": now + timedelta(hours=self.expiry_hours),
            "iat": now,
        }
        token = jwt.encode(payload, self.secret, algorithm="HS256")
        logger.debug(f"Created JWT token for user {user_id}")
        return token

    def decode_token(self, token: str) -> dict:
        """
        Decode and validate a JWT token.

        Args:
            token: JWT token string

        Returns:
            Decoded payload dictionary

        Raises:
            jwt.ExpiredSignatureError: If token has expired
            jwt.InvalidTokenError: If token is invalid
        """
        return jwt.decode(token, self.secret, algorithms=["HS256"])

    def get_expiry_seconds(self) -> int:
        """Get token expiry time in seconds."""
        return self.expiry_hours * 3600
