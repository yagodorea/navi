"""Tests for authentication and authorization."""

from typing import AsyncGenerator
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from fastapi import Depends, FastAPI, HTTPException
from httpx import ASGITransport, AsyncClient

from navi.service.auth import (
    APIKeyInfo,
    JWTPayload,
    require_permission,
    verify_api_key,
    verify_jwt,
)
from navi.service.jwt_service import JWTService
from navi.service.permissions import ALL_PERMISSIONS, Permission
from navi.service.repositories.api_key import hash_api_key


class TestJWTPayload:
    """Tests for JWTPayload dataclass."""

    def test_has_permission_true(self):
        """Test has_permission returns True when permission exists."""
        payload = JWTPayload(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions", "manage_context"],
        )

        assert payload.has_permission(Permission.MANAGE_SESSIONS) is True
        assert payload.has_permission(Permission.MANAGE_CONTEXT) is True

    def test_has_permission_false(self):
        """Test has_permission returns False when permission missing."""
        payload = JWTPayload(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],
        )

        assert payload.has_permission(Permission.MANAGE_USERS) is False
        assert payload.has_permission(Permission.MANAGE_CONTEXT) is False

    def test_has_permission_empty_list(self):
        """Test has_permission with empty permissions list."""
        payload = JWTPayload(
            user_id="user-123",
            org_id="org-456",
            permissions=[],
        )

        assert payload.has_permission(Permission.MANAGE_SESSIONS) is False
        assert payload.has_permission(Permission.MANAGE_CONTEXT) is False
        assert payload.has_permission(Permission.MANAGE_USERS) is False


class TestAPIKeyInfo:
    """Tests for APIKeyInfo dataclass and rate limiting."""

    def test_rate_limit_allows_request(self):
        """Test that requests within rate limit are allowed."""
        key_info = APIKeyInfo(key="sk-test", name="test", rate_limit=100)

        allowed, retry_after = key_info.check_rate_limit()

        assert allowed is True
        assert retry_after == 0.0

    def test_rate_limit_multiple_requests(self):
        """Test multiple requests within rate limit."""
        key_info = APIKeyInfo(key="sk-test", name="test", rate_limit=100)

        # Make several requests
        for _ in range(50):
            allowed, _ = key_info.check_rate_limit()
            assert allowed is True

    def test_rate_limit_exceeded(self):
        """Test that rate limit is enforced."""
        key_info = APIKeyInfo(key="sk-test", name="test", rate_limit=5)

        # Exhaust the rate limit
        for _ in range(5):
            allowed, _ = key_info.check_rate_limit()
            assert allowed is True

        # Next request should be denied
        allowed, retry_after = key_info.check_rate_limit()
        assert allowed is False
        assert retry_after > 0

    def test_tokens_initialized_to_rate_limit(self):
        """Test that tokens are initialized to rate_limit value."""
        key_info = APIKeyInfo(key="sk-test", name="test", rate_limit=100)
        assert key_info.tokens == 100.0


class TestAuthDisabled:
    """Tests for authentication when disabled."""

    @pytest.fixture
    def app_auth_disabled(self) -> FastAPI:
        """Create a FastAPI app with auth disabled."""
        app = FastAPI()
        app.state.auth_enabled = False
        app.state.jwt_service = JWTService(secret="test", expiry_hours=24)
        app.state.api_keys = {}

        @app.get("/protected-jwt")
        async def protected_jwt(payload: JWTPayload = Depends(verify_jwt)):
            return {"user_id": payload.user_id, "permissions": payload.permissions}

        @app.get("/protected-api-key")
        async def protected_api_key(key_info: APIKeyInfo = Depends(verify_api_key)):
            return {"name": key_info.name}

        @app.get("/protected-permission")
        async def protected_permission(
            payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS))
        ):
            return {"user_id": payload.user_id}

        return app

    @pytest_asyncio.fixture
    async def client_auth_disabled(
        self, app_auth_disabled: FastAPI
    ) -> AsyncGenerator[AsyncClient, None]:
        """Create a client for auth-disabled app."""
        transport = ASGITransport(app=app_auth_disabled)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_jwt_endpoint_returns_anonymous(self, client_auth_disabled: AsyncClient):
        """Test that JWT endpoint returns anonymous user when auth disabled."""
        response = await client_auth_disabled.get("/protected-jwt")

        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "anonymous"
        assert set(data["permissions"]) == set(ALL_PERMISSIONS)

    async def test_api_key_endpoint_returns_anonymous(
        self, client_auth_disabled: AsyncClient
    ):
        """Test that API key endpoint returns anonymous when auth disabled."""
        response = await client_auth_disabled.get("/protected-api-key")

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "anonymous"

    async def test_permission_endpoint_allows_without_token(
        self, client_auth_disabled: AsyncClient
    ):
        """Test that permission-protected endpoint allows access when auth disabled."""
        response = await client_auth_disabled.get("/protected-permission")

        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "anonymous"


class TestJWTValidation:
    """Tests for JWT validation when auth is enabled."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret="test-secret", expiry_hours=24)

    @pytest.fixture
    def app_auth_enabled(self, jwt_service: JWTService) -> FastAPI:
        """Create a FastAPI app with auth enabled."""
        app = FastAPI()
        app.state.auth_enabled = True
        app.state.jwt_service = jwt_service
        app.state.api_keys = {}

        @app.get("/protected")
        async def protected(payload: JWTPayload = Depends(verify_jwt)):
            return {
                "user_id": payload.user_id,
                "org_id": payload.org_id,
                "permissions": payload.permissions,
            }

        return app

    @pytest_asyncio.fixture
    async def client_auth_enabled(
        self, app_auth_enabled: FastAPI
    ) -> AsyncGenerator[AsyncClient, None]:
        """Create a client for auth-enabled app."""
        transport = ASGITransport(app=app_auth_enabled)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_valid_jwt_accepted(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that a valid JWT is accepted."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],
        )

        response = await client_auth_enabled.get(
            "/protected", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "user-123"
        assert data["org_id"] == "org-456"
        assert data["permissions"] == ["manage_sessions"]

    async def test_missing_token_returns_401(self, client_auth_enabled: AsyncClient):
        """Test that missing token returns 401."""
        response = await client_auth_enabled.get("/protected")

        assert response.status_code == 401
        assert "Missing authentication token" in response.json()["detail"]

    async def test_invalid_token_returns_401(self, client_auth_enabled: AsyncClient):
        """Test that invalid token returns 401."""
        response = await client_auth_enabled.get(
            "/protected", headers={"Authorization": "Bearer invalid-token"}
        )

        assert response.status_code == 401
        assert "Invalid token" in response.json()["detail"]

    async def test_wrong_secret_returns_401(self, client_auth_enabled: AsyncClient):
        """Test that token signed with wrong secret returns 401."""
        # Create token with different secret
        other_service = JWTService(secret="wrong-secret", expiry_hours=24)
        token = other_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],
        )

        response = await client_auth_enabled.get(
            "/protected", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 401


class TestPermissionEnforcement:
    """Tests for permission enforcement."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret="test-secret", expiry_hours=24)

    @pytest.fixture
    def app_with_permissions(self, jwt_service: JWTService) -> FastAPI:
        """Create a FastAPI app with permission-protected endpoints."""
        app = FastAPI()
        app.state.auth_enabled = True
        app.state.jwt_service = jwt_service

        @app.get("/sessions")
        async def get_sessions(
            payload: JWTPayload = Depends(require_permission(Permission.MANAGE_SESSIONS))
        ):
            return {"resource": "sessions", "user_id": payload.user_id}

        @app.get("/organizations")
        async def get_orgs(
            payload: JWTPayload = Depends(require_permission(Permission.MANAGE_CONTEXT))
        ):
            return {"resource": "organizations", "user_id": payload.user_id}

        @app.get("/users")
        async def get_users(
            payload: JWTPayload = Depends(require_permission(Permission.MANAGE_USERS))
        ):
            return {"resource": "users", "user_id": payload.user_id}

        return app

    @pytest_asyncio.fixture
    async def client_with_permissions(
        self, app_with_permissions: FastAPI
    ) -> AsyncGenerator[AsyncClient, None]:
        """Create a client for permission-protected app."""
        transport = ASGITransport(app=app_with_permissions)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_permission_granted(
        self, client_with_permissions: AsyncClient, jwt_service: JWTService
    ):
        """Test that request succeeds when permission is granted."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],
        )

        response = await client_with_permissions.get(
            "/sessions", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["resource"] == "sessions"
        assert data["user_id"] == "user-123"

    async def test_permission_denied_returns_403(
        self, client_with_permissions: AsyncClient, jwt_service: JWTService
    ):
        """Test that request fails with 403 when permission is missing."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],  # No manage_context
        )

        response = await client_with_permissions.get(
            "/organizations", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert "manage_context required" in response.json()["detail"]

    async def test_multiple_permissions_different_endpoints(
        self, client_with_permissions: AsyncClient, jwt_service: JWTService
    ):
        """Test accessing multiple endpoints with different permission requirements."""
        # Token with multiple permissions
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions", "manage_context"],
        )

        # Should succeed for sessions
        response = await client_with_permissions.get(
            "/sessions", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200

        # Should succeed for organizations
        response = await client_with_permissions.get(
            "/organizations", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 200

        # Should fail for users (missing manage_users)
        response = await client_with_permissions.get(
            "/users", headers={"Authorization": f"Bearer {token}"}
        )
        assert response.status_code == 403

    async def test_all_permissions(
        self, client_with_permissions: AsyncClient, jwt_service: JWTService
    ):
        """Test that user with all permissions can access everything."""
        token = jwt_service.create_token(
            user_id="admin",
            org_id="org-456",
            permissions=["manage_sessions", "manage_context", "manage_users"],
        )

        # Should succeed for all endpoints
        for endpoint in ["/sessions", "/organizations", "/users"]:
            response = await client_with_permissions.get(
                endpoint, headers={"Authorization": f"Bearer {token}"}
            )
            assert response.status_code == 200


class TestAPIKeyValidation:
    """Tests for API key validation."""

    @pytest.fixture
    def app_with_api_keys(self) -> FastAPI:
        """Create a FastAPI app with API key auth."""
        app = FastAPI()
        app.state.auth_enabled = True
        app.state.jwt_service = JWTService(secret="test", expiry_hours=24)
        # API keys are stored hashed for security
        app.state.api_keys = {
            hash_api_key("sk-test-key"): APIKeyInfo(key=hash_api_key("sk-test-key"), name="test-key", rate_limit=100),
            hash_api_key("sk-limited"): APIKeyInfo(key=hash_api_key("sk-limited"), name="limited-key", rate_limit=2),
        }

        @app.get("/protected")
        async def protected(key_info: APIKeyInfo = Depends(verify_api_key)):
            return {"name": key_info.name, "rate_limit": key_info.rate_limit}

        return app

    @pytest_asyncio.fixture
    async def client_with_api_keys(
        self, app_with_api_keys: FastAPI
    ) -> AsyncGenerator[AsyncClient, None]:
        """Create a client for API key protected app."""
        transport = ASGITransport(app=app_with_api_keys)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_valid_api_key_accepted(self, client_with_api_keys: AsyncClient):
        """Test that valid API key is accepted."""
        response = await client_with_api_keys.get(
            "/protected", headers={"Authorization": "Bearer sk-test-key"}
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "test-key"

    async def test_invalid_api_key_returns_401(self, client_with_api_keys: AsyncClient):
        """Test that invalid API key returns 401."""
        response = await client_with_api_keys.get(
            "/protected", headers={"Authorization": "Bearer sk-invalid"}
        )

        assert response.status_code == 401
        assert "Invalid API key" in response.json()["detail"]

    async def test_missing_api_key_returns_401(self, client_with_api_keys: AsyncClient):
        """Test that missing API key returns 401."""
        response = await client_with_api_keys.get("/protected")

        assert response.status_code == 401
        assert "Missing API key" in response.json()["detail"]

    async def test_rate_limiting(self, client_with_api_keys: AsyncClient):
        """Test that rate limiting works."""
        # Make requests up to the limit
        for _ in range(2):
            response = await client_with_api_keys.get(
                "/protected", headers={"Authorization": "Bearer sk-limited"}
            )
            assert response.status_code == 200

        # Next request should be rate limited
        response = await client_with_api_keys.get(
            "/protected", headers={"Authorization": "Bearer sk-limited"}
        )
        assert response.status_code == 429
        assert "Rate limit exceeded" in response.json()["detail"]
        assert "Retry-After" in response.headers

    async def test_raw_api_key_format_accepted(self, client_with_api_keys: AsyncClient):
        """Test that raw API key (without Bearer prefix) is accepted."""
        response = await client_with_api_keys.get(
            "/protected", headers={"Authorization": "sk-test-key"}
        )

        assert response.status_code == 200
