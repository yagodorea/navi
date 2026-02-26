"""Integration tests for permission enforcement on routes."""

from typing import AsyncGenerator

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from navi.service.jwt_service import JWTService

from .conftest import TEST_JWT_SECRET, create_test_token


class TestSessionPermissions:
    """Tests for permission enforcement on session routes."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret=TEST_JWT_SECRET, expiry_hours=24)

    async def test_sessions_requires_manage_sessions_permission(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that sessions endpoint requires manage_sessions permission."""
        # Token without manage_sessions
        token = create_test_token(
            jwt_service, permissions=["manage_context", "manage_users"]
        )

        response = await client_auth_enabled.get(
            "/sessions", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert "manage_sessions required" in response.json()["detail"]

    async def test_sessions_allowed_with_manage_sessions(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that sessions endpoint allows access with manage_sessions."""
        token = create_test_token(jwt_service, permissions=["manage_sessions"])

        response = await client_auth_enabled.get(
            "/sessions", headers={"Authorization": f"Bearer {token}"}
        )

        # Should get 501 because Supabase is not enabled, not 403
        assert response.status_code == 501


class TestOrganizationPermissions:
    """Tests for permission enforcement on organization routes."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret=TEST_JWT_SECRET, expiry_hours=24)

    async def test_organizations_requires_manage_context_permission(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that organizations endpoint requires manage_context permission."""
        token = create_test_token(
            jwt_service, permissions=["manage_sessions", "manage_users"]
        )

        response = await client_auth_enabled.get(
            "/organizations", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert "manage_context required" in response.json()["detail"]

    async def test_organizations_allowed_with_manage_context(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that organizations endpoint allows access with manage_context."""
        token = create_test_token(jwt_service, permissions=["manage_context"])

        response = await client_auth_enabled.get(
            "/organizations", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200


class TestUserPermissions:
    """Tests for permission enforcement on user routes."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret=TEST_JWT_SECRET, expiry_hours=24)

    async def test_users_requires_manage_users_permission(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that users endpoint requires manage_users permission."""
        token = create_test_token(
            jwt_service, permissions=["manage_sessions", "manage_context"]
        )

        response = await client_auth_enabled.get(
            "/users", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert "manage_users required" in response.json()["detail"]

    async def test_users_allowed_with_manage_users(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that users endpoint allows access with manage_users."""
        token = create_test_token(jwt_service, permissions=["manage_users"])

        response = await client_auth_enabled.get(
            "/users", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200


class TestApiKeyPermissions:
    """Tests for permission enforcement on API key routes."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret=TEST_JWT_SECRET, expiry_hours=24)

    async def test_api_keys_requires_manage_users_permission(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that api-keys endpoint requires manage_users permission."""
        token = create_test_token(
            jwt_service, permissions=["manage_sessions", "manage_context"]
        )

        response = await client_auth_enabled.get(
            "/api-keys", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert "manage_users required" in response.json()["detail"]

    async def test_api_keys_allowed_with_manage_users(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that api-keys endpoint allows access with manage_users."""
        token = create_test_token(jwt_service, permissions=["manage_users"])

        response = await client_auth_enabled.get(
            "/api-keys", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200


class TestPositionPermissions:
    """Tests for permission enforcement on position routes."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret=TEST_JWT_SECRET, expiry_hours=24)

    async def test_positions_requires_manage_context_permission(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that positions endpoint requires manage_context permission."""
        token = create_test_token(
            jwt_service, permissions=["manage_sessions", "manage_users"]
        )

        response = await client_auth_enabled.get(
            "/positions", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 403
        assert "manage_context required" in response.json()["detail"]

    async def test_positions_allowed_with_manage_context(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that positions endpoint allows access with manage_context."""
        token = create_test_token(jwt_service, permissions=["manage_context"])

        response = await client_auth_enabled.get(
            "/positions", headers={"Authorization": f"Bearer {token}"}
        )

        assert response.status_code == 200


class TestMissingToken:
    """Tests for endpoints when token is missing."""

    async def test_missing_token_returns_401(self, client_auth_enabled: AsyncClient):
        """Test that missing token returns 401."""
        response = await client_auth_enabled.get("/organizations")

        assert response.status_code == 401
        assert "Missing authentication token" in response.json()["detail"]

    async def test_invalid_token_returns_401(self, client_auth_enabled: AsyncClient):
        """Test that invalid token returns 401."""
        response = await client_auth_enabled.get(
            "/organizations", headers={"Authorization": "Bearer invalid-token"}
        )

        assert response.status_code == 401


class TestAdminAccess:
    """Tests for admin user with all permissions."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret=TEST_JWT_SECRET, expiry_hours=24)

    async def test_admin_can_access_all_endpoints(
        self, client_auth_enabled: AsyncClient, jwt_service: JWTService
    ):
        """Test that a user with all permissions can access all endpoints."""
        token = create_test_token(
            jwt_service,
            permissions=["manage_sessions", "manage_context", "manage_users"],
        )
        headers = {"Authorization": f"Bearer {token}"}

        # Test organizations
        response = await client_auth_enabled.get("/organizations", headers=headers)
        assert response.status_code == 200

        # Test users
        response = await client_auth_enabled.get("/users", headers=headers)
        assert response.status_code == 200

        # Test api-keys
        response = await client_auth_enabled.get("/api-keys", headers=headers)
        assert response.status_code == 200

        # Test positions
        response = await client_auth_enabled.get("/positions", headers=headers)
        assert response.status_code == 200

        # Test sessions (will get 501 because Supabase not enabled, not 403)
        response = await client_auth_enabled.get("/sessions", headers=headers)
        assert response.status_code == 501
