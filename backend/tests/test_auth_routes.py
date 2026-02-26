"""Tests for authentication routes (token exchange)."""

from typing import AsyncGenerator
from unittest.mock import MagicMock

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from navi.service.auth import APIKeyInfo
from navi.service.jwt_service import JWTService
from navi.service.repositories import ApiKeyRepository
from navi.service.repositories.api_key import hash_api_key
from navi.service.routes.auth import router as auth_router


def create_mock_supabase_client() -> MagicMock:
    """Create a mock Supabase AsyncClient for API keys."""
    client = MagicMock()
    client._api_keys = {}

    def table(table_name: str):
        """Mock table() method."""
        table_mock = MagicMock()

        def select(columns: str):
            """Mock select() method."""
            select_mock = MagicMock()

            async def execute():
                """Mock execute() method that returns all API keys."""
                result = MagicMock()
                result.data = list(client._api_keys.values())
                return result

            select_mock.execute = execute
            return select_mock

        table_mock.select = select
        return table_mock

    client.table = table
    return client


class TestTokenExchange:
    """Tests for the POST /auth/token endpoint."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService for testing."""
        return JWTService(secret="test-secret", expiry_hours=24)

    @pytest.fixture
    def mock_supabase_client(self) -> MagicMock:
        """Create a mock Supabase AsyncClient."""
        return create_mock_supabase_client()

    @pytest.fixture
    def api_key_repo(self, mock_supabase_client: MagicMock) -> ApiKeyRepository:
        """Create an ApiKeyRepository with mock Supabase client."""
        return ApiKeyRepository(mock_supabase_client)

    @pytest.fixture
    def app_with_token_exchange(
        self, jwt_service: JWTService, api_key_repo: ApiKeyRepository
    ) -> FastAPI:
        """Create a FastAPI app with token exchange endpoint."""
        app = FastAPI()
        app.state.auth_enabled = True
        app.state.jwt_service = jwt_service
        app.state.api_key_repo = api_key_repo

        # Add test API keys to the in-memory store (keys are hashed for security)
        app.state.api_keys = {
            hash_api_key("sk-test-key"): APIKeyInfo(
                key=hash_api_key("sk-test-key"), name="test-key", rate_limit=100
            ),
        }

        app.include_router(auth_router)
        return app

    @pytest_asyncio.fixture
    async def client(
        self, app_with_token_exchange: FastAPI
    ) -> AsyncGenerator[AsyncClient, None]:
        """Create a client for testing."""
        transport = ASGITransport(app=app_with_token_exchange)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_token_exchange_success(
        self, client: AsyncClient, mock_supabase_client: MagicMock
    ):
        """Test successful token exchange with API key."""
        # Add an API key to the mock database (value is hashed)
        mock_supabase_client._api_keys["key-123"] = {
            "id": "key-123",
            "value_hash": hash_api_key("sk-test-key"),
            "user_id": "user-456",
            "org_id": "org-789",
            "permissions": ["manage_sessions", "manage_context"],
            "name": "Test Key",
            "rate_limit": 100,
            "created_at": "2024-01-01T00:00:00Z",
        }

        response = await client.post(
            "/auth/token", headers={"Authorization": "Bearer sk-test-key"}
        )

        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert data["token_type"] == "bearer"
        assert data["expires_in"] == 24 * 3600

    async def test_token_exchange_invalid_api_key(self, client: AsyncClient):
        """Test token exchange with invalid API key."""
        response = await client.post(
            "/auth/token", headers={"Authorization": "Bearer sk-invalid"}
        )

        assert response.status_code == 401
        assert "Invalid API key" in response.json()["detail"]

    async def test_token_exchange_missing_api_key(self, client: AsyncClient):
        """Test token exchange without API key."""
        response = await client.post("/auth/token")

        assert response.status_code == 401
        assert "Missing API key" in response.json()["detail"]

    async def test_token_contains_correct_claims(
        self, client: AsyncClient, mock_supabase_client: MagicMock, jwt_service: JWTService
    ):
        """Test that exchanged token contains correct claims."""
        # Add an API key to the mock database (value is hashed)
        mock_supabase_client._api_keys["key-123"] = {
            "id": "key-123",
            "value_hash": hash_api_key("sk-test-key"),
            "user_id": "user-456",
            "org_id": "org-789",
            "permissions": ["manage_sessions", "manage_users"],
            "name": "Test Key",
            "rate_limit": 100,
            "created_at": "2024-01-01T00:00:00Z",
        }

        response = await client.post(
            "/auth/token", headers={"Authorization": "Bearer sk-test-key"}
        )

        assert response.status_code == 200
        token = response.json()["access_token"]

        # Decode and verify claims
        decoded = jwt_service.decode_token(token)
        assert decoded["sub"] == "user-456"
        assert decoded["org_id"] == "org-789"
        assert decoded["permissions"] == ["manage_sessions", "manage_users"]
        assert decoded["api_key_id"] == "key-123"

    async def test_token_exchange_empty_permissions(
        self, client: AsyncClient, mock_supabase_client: MagicMock, jwt_service: JWTService
    ):
        """Test token exchange when API key has no permissions."""
        # Add an API key with empty permissions (value is hashed)
        mock_supabase_client._api_keys["key-empty"] = {
            "id": "key-empty",
            "value_hash": hash_api_key("sk-test-key"),
            "user_id": "user-456",
            "org_id": "org-789",
            "permissions": [],
            "name": "Empty Permissions Key",
            "rate_limit": 100,
            "created_at": "2024-01-01T00:00:00Z",
        }

        response = await client.post(
            "/auth/token", headers={"Authorization": "Bearer sk-test-key"}
        )

        assert response.status_code == 200
        token = response.json()["access_token"]
        decoded = jwt_service.decode_token(token)
        assert decoded["permissions"] == []


class TestTokenExchangeAuthDisabled:
    """Tests for token exchange when auth is disabled."""

    @pytest.fixture
    def app_auth_disabled(self) -> FastAPI:
        """Create a FastAPI app with auth disabled."""
        app = FastAPI()
        app.state.auth_enabled = False
        app.state.jwt_service = JWTService(secret="test", expiry_hours=24)
        app.state.api_key_repo = ApiKeyRepository(None)
        app.state.api_keys = {}

        app.include_router(auth_router)
        return app

    @pytest_asyncio.fixture
    async def client(
        self, app_auth_disabled: FastAPI
    ) -> AsyncGenerator[AsyncClient, None]:
        """Create a client for testing."""
        transport = ASGITransport(app=app_auth_disabled)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_token_exchange_without_api_key_when_auth_disabled(
        self, client: AsyncClient
    ):
        """Test that token exchange works without API key when auth is disabled."""
        response = await client.post("/auth/token")

        # Should succeed because auth is disabled
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data


class TestTokenExchangeNoJWTService:
    """Tests for token exchange when JWT service is not configured."""

    @pytest.fixture
    def app_no_jwt_service(self) -> FastAPI:
        """Create a FastAPI app without JWT service."""
        app = FastAPI()
        app.state.auth_enabled = True
        app.state.jwt_service = None  # No JWT service
        # API keys are stored hashed for security
        app.state.api_keys = {
            hash_api_key("sk-test-key"): APIKeyInfo(
                key=hash_api_key("sk-test-key"), name="test", rate_limit=100
            ),
        }
        app.state.api_key_repo = ApiKeyRepository(None)

        app.include_router(auth_router)
        return app

    @pytest_asyncio.fixture
    async def client(
        self, app_no_jwt_service: FastAPI
    ) -> AsyncGenerator[AsyncClient, None]:
        """Create a client for testing."""
        transport = ASGITransport(app=app_no_jwt_service)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            yield ac

    async def test_token_exchange_fails_without_jwt_service(self, client: AsyncClient):
        """Test that token exchange fails when JWT service is not configured."""
        response = await client.post(
            "/auth/token", headers={"Authorization": "Bearer sk-test-key"}
        )

        assert response.status_code == 500
        assert "JWT service not configured" in response.json()["detail"]
