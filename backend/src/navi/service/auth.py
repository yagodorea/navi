"""Authentication module for service mode."""

from dataclasses import dataclass, field
from time import time
from typing import Callable, Optional

import jwt
from fastapi import Depends, HTTPException, Query, Request
from fastapi.security import APIKeyHeader

from ..utils.logger import get_logger
from .permissions import Permission
from .repositories.api_key import hash_api_key

logger = get_logger(__name__)

API_KEY_HEADER = APIKeyHeader(name="Authorization", auto_error=False)


@dataclass
class APIKeyInfo:
    """Information about an API key including rate limiting state."""

    key: str
    name: str
    rate_limit: int  # requests per minute
    # Rate limiting state (token bucket)
    tokens: float = field(default=0.0, init=False)
    last_refill: float = field(default_factory=time, init=False)

    def __post_init__(self):
        """Initialize tokens to the rate limit."""
        self.tokens = float(self.rate_limit)

    def check_rate_limit(self) -> tuple[bool, float]:
        """
        Check if request is allowed under rate limit.

        Returns:
            Tuple of (allowed, retry_after_seconds)
        """
        now = time()

        # Refill tokens based on time elapsed
        elapsed = now - self.last_refill
        refill_amount = elapsed * (self.rate_limit / 60.0)
        self.tokens = min(self.rate_limit, self.tokens + refill_amount)
        self.last_refill = now

        # Check if we have a token available
        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True, 0.0
        else:
            # Calculate how long until we have a token
            tokens_needed = 1.0 - self.tokens
            retry_after = tokens_needed / (self.rate_limit / 60.0)
            return False, retry_after


@dataclass
class JWTPayload:
    """Decoded JWT token payload."""

    user_id: str
    org_id: str
    permissions: list[str]
    api_key_id: Optional[str] = None

    def has_permission(self, permission: Permission) -> bool:
        """Check if the payload has a specific permission."""
        return permission.value in self.permissions


def _extract_bearer_token(auth_header: Optional[str]) -> Optional[str]:
    """Extract token from Bearer authorization header."""
    if not auth_header:
        return None

    parts = auth_header.split()
    if len(parts) == 2 and parts[0].lower() == "bearer":
        return parts[1]

    # Also accept raw token for flexibility (API keys start with sk-)
    if auth_header.startswith("sk-"):
        return auth_header

    return None


def _validate_api_key(request: Request, token: Optional[str]) -> APIKeyInfo:
    """
    Validate API key and check rate limit.

    Args:
        request: FastAPI request object
        token: The API key token

    Returns:
        APIKeyInfo for the validated key

    Raises:
        HTTPException: 401 if key is invalid, 429 if rate limited
    """
    # Check if auth is enabled
    if not getattr(request.app.state, "auth_enabled", False):
        # Auth disabled - return a dummy key info
        return APIKeyInfo(key="", name="anonymous", rate_limit=9999)

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Missing API key",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Hash the token and look up the API key
    token_hash = hash_api_key(token)
    api_keys = getattr(request.app.state, "api_keys", {})
    key_info = api_keys.get(token_hash)

    if key_info is None:
        logger.warning(f"Invalid API key attempted: {token[:8]}...")
        raise HTTPException(
            status_code=401,
            detail="Invalid API key",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Check rate limit
    allowed, retry_after = key_info.check_rate_limit()
    if not allowed:
        logger.warning(f"Rate limit exceeded for key: {key_info.name}")
        raise HTTPException(
            status_code=429,
            detail="Rate limit exceeded",
            headers={"Retry-After": str(int(retry_after) + 1)},
        )

    return key_info


def _validate_jwt(request: Request, token: Optional[str]) -> JWTPayload:
    """
    Validate JWT token.

    Args:
        request: FastAPI request object
        token: The JWT token

    Returns:
        JWTPayload with decoded token data

    Raises:
        HTTPException: 401 if token is invalid or expired
    """
    # Check if auth is enabled
    if not getattr(request.app.state, "auth_enabled", False):
        # Auth disabled - return a dummy payload with all permissions
        from .permissions import ALL_PERMISSIONS

        return JWTPayload(
            user_id="anonymous",
            org_id="anonymous",
            permissions=ALL_PERMISSIONS,
        )

    if not token:
        raise HTTPException(
            status_code=401,
            detail="Missing authentication token",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Get JWT service
    jwt_service = getattr(request.app.state, "jwt_service", None)
    if jwt_service is None:
        logger.error("JWT service not initialized")
        raise HTTPException(
            status_code=500,
            detail="Authentication service not configured",
        )

    try:
        payload = jwt_service.decode_token(token)
        return JWTPayload(
            user_id=payload["sub"],
            org_id=payload["org_id"],
            permissions=payload.get("permissions", []),
            api_key_id=payload.get("api_key_id"),
        )
    except jwt.ExpiredSignatureError:
        raise HTTPException(
            status_code=401,
            detail="Token has expired",
            headers={"WWW-Authenticate": "Bearer"},
        )
    except jwt.InvalidTokenError as e:
        logger.warning(f"Invalid JWT token: {e}")
        raise HTTPException(
            status_code=401,
            detail="Invalid token",
            headers={"WWW-Authenticate": "Bearer"},
        )


async def verify_api_key(
    request: Request, api_key_header: Optional[str] = Depends(API_KEY_HEADER)
) -> APIKeyInfo:
    """
    Dependency for API key validation (used for token exchange).

    Extracts API key from Authorization header and validates it.
    """
    token = _extract_bearer_token(api_key_header)
    return _validate_api_key(request, token)


async def verify_api_key_ws(
    request: Request,
    token: Optional[str] = Query(None, description="API key for WebSocket auth"),
) -> APIKeyInfo:
    """
    Dependency for WebSocket endpoints using API key.

    Extracts API key from query parameter since WebSocket
    connections cannot use custom headers.
    """
    return _validate_api_key(request, token)


async def verify_jwt(
    request: Request, api_key_header: Optional[str] = Depends(API_KEY_HEADER)
) -> JWTPayload:
    """
    Dependency for JWT validation on REST endpoints.

    Extracts JWT from Authorization header and validates it.
    """
    token = _extract_bearer_token(api_key_header)
    return _validate_jwt(request, token)


async def verify_jwt_ws(
    request: Request,
    token: Optional[str] = Query(None, description="JWT token for WebSocket auth"),
) -> JWTPayload:
    """
    Dependency for WebSocket endpoints using JWT.

    Extracts JWT from query parameter since WebSocket
    connections cannot use custom headers.
    """
    return _validate_jwt(request, token)


def require_permission(
    permission: Permission,
) -> Callable[[JWTPayload], JWTPayload]:
    """
    Create a dependency that requires a specific permission.

    Args:
        permission: The permission required to access the endpoint

    Returns:
        A dependency function that validates the permission

    Example:
        @router.get("/sessions")
        async def list_sessions(
            jwt_payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS))
        ):
            ...
    """

    async def check_permission(
        request: Request, api_key_header: Optional[str] = Depends(API_KEY_HEADER)
    ) -> JWTPayload:
        token = _extract_bearer_token(api_key_header)
        payload = _validate_jwt(request, token)

        if not payload.has_permission(permission):
            logger.warning(
                f"Permission denied: user {payload.user_id} lacks {permission.value}"
            )
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: {permission.value} required",
            )

        return payload

    return check_permission


def require_permission_ws(
    permission: Permission,
) -> Callable[[JWTPayload], JWTPayload]:
    """
    Create a dependency that requires a specific permission for WebSocket.

    Args:
        permission: The permission required to access the endpoint

    Returns:
        A dependency function that validates the permission
    """

    async def check_permission(
        request: Request,
        token: Optional[str] = Query(None, description="JWT token for WebSocket auth"),
    ) -> JWTPayload:
        payload = _validate_jwt(request, token)

        if not payload.has_permission(permission):
            logger.warning(
                f"Permission denied: user {payload.user_id} lacks {permission.value}"
            )
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied: {permission.value} required",
            )

        return payload

    return check_permission
