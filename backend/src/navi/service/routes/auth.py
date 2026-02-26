"""Authentication route handlers."""

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from ..auth import APIKeyInfo, verify_api_key
from ...utils.logger import get_logger

logger = get_logger(__name__)

router = APIRouter(tags=["auth"])


class TokenResponse(BaseModel):
    """Response model for token exchange."""

    access_token: str
    token_type: str = "bearer"
    expires_in: int


@router.post("/auth/token", response_model=TokenResponse)
async def get_token(
    request: Request,
    api_key_info: APIKeyInfo = Depends(verify_api_key),
) -> TokenResponse:
    """
    Exchange an API key for a JWT token.

    The API key must be provided in the Authorization header as a Bearer token.
    Returns a JWT token containing the user's permissions.
    """
    # Get the API key value to look up full details from database
    api_key_value = api_key_info.key

    # Get JWT service
    jwt_service = getattr(request.app.state, "jwt_service", None)
    if jwt_service is None:
        raise HTTPException(
            status_code=500,
            detail="JWT service not configured",
        )

    # Get API key repository to look up full key details
    api_key_repo = getattr(request.app.state, "api_key_repo", None)

    # Default values if we can't look up the key
    user_id = "unknown"
    org_id = "unknown"
    permissions: list[str] = []
    api_key_id = None

    # Try to look up the API key in the database for full details
    if api_key_repo and api_key_repo.enabled and api_key_value:
        # Find the API key by value_hash (api_key_value is already hashed)
        all_keys = await api_key_repo.list_all()
        for db_key in all_keys:
            if db_key.value_hash == api_key_value:
                user_id = db_key.user_id
                org_id = db_key.org_id
                permissions = db_key.permissions
                api_key_id = db_key.id
                break

    # Create JWT token
    token = jwt_service.create_token(
        user_id=user_id,
        org_id=org_id,
        permissions=permissions,
        api_key_id=api_key_id,
    )

    logger.info(f"Issued JWT token for user {user_id} with permissions {permissions}")

    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=jwt_service.get_expiry_seconds(),
    )
