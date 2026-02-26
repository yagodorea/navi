"""Shared pytest fixtures for testing."""

import asyncio
from datetime import datetime, timezone
from typing import AsyncGenerator, Generator
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from navi.service.auth import APIKeyInfo
from navi.service.jwt_service import JWTService
from navi.service.repositories import (
    OrganizationRepository,
    UserRepository,
    ApiKeyRepository,
    PositionRepository,
)
from navi.service.routes import router


# Test secret for JWT
TEST_JWT_SECRET = "test-jwt-secret-for-testing"


@pytest.fixture(scope="session")
def event_loop() -> Generator[asyncio.AbstractEventLoop, None, None]:
    """Create an event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


def create_mock_supabase_table(table_name: str) -> MagicMock:
    """Create a mock Supabase table with common async methods."""

    # Storage for documents
    _docs: dict = {}

    def create_table_mock():
        """Create a new table mock that resets chained state."""
        # Use a simple object instead of MagicMock to avoid auto-generation of mock attributes
        class TableMock:
            def __init__(self):
                self._query_filter = {}
                self._order_field = None
                self._order_desc = False
                self._range_start = 0
                self._range_end = None

        table = TableMock()

        def select(columns: str = "*"):
            table._select_columns = columns
            return table

        def eq(field: str, value):
            table._query_filter[field] = value
            return table

        def order(field: str, desc: bool = False):
            table._order_field = field
            table._order_desc = desc
            return table

        def range(start: int, end: int):
            table._range_start = start
            table._range_end = end + 1
            return table

        def insert(data: dict):
            table._insert_data = data
            return table

        def update(data: dict):
            table._update_data = data
            return table

        def delete():
            table._delete = True
            return table

        async def execute():
            result = MagicMock()

            # Handle insert
            if hasattr(table, '_insert_data'):
                doc = table._insert_data
                doc_id = doc.get("id", f"auto-{len(_docs)}")
                # Add timestamps if not present
                if "created_at" not in doc:
                    doc["created_at"] = datetime.now(timezone.utc).isoformat()
                _docs[doc_id] = doc.copy()
                result.data = [doc]
                return result

            # Handle update
            if hasattr(table, '_update_data'):
                updated = []
                for doc_id, doc in _docs.items():
                    match = all(doc.get(k) == v for k, v in table._query_filter.items())
                    if match:
                        doc.update(table._update_data)
                        updated.append(doc)
                result.data = updated
                return result

            # Handle delete
            if hasattr(table, '_delete') and table._delete:
                deleted = []
                to_delete = []
                for doc_id, doc in _docs.items():
                    match = all(doc.get(k) == v for k, v in table._query_filter.items())
                    if match:
                        deleted.append(doc)
                        to_delete.append(doc_id)
                for doc_id in to_delete:
                    del _docs[doc_id]
                result.data = deleted
                return result

            # Handle select
            docs = list(_docs.values())

            # Apply filter
            if table._query_filter:
                filtered = []
                for doc in docs:
                    match = all(doc.get(k) == v for k, v in table._query_filter.items())
                    if match:
                        filtered.append(doc)
                docs = filtered

            # Apply order
            if table._order_field:
                docs = sorted(
                    docs,
                    key=lambda x: x.get(table._order_field, ""),
                    reverse=table._order_desc
                )

            # Apply range (pagination)
            if table._range_end is not None:
                docs = docs[table._range_start:table._range_end]

            result.data = docs
            return result

        table.select = select
        table.eq = eq
        table.order = order
        table.range = range
        table.insert = insert
        table.update = update
        table.delete = delete
        table.execute = execute

        return table

    return create_table_mock


def create_mock_supabase_client() -> MagicMock:
    """Create a mock Supabase async client."""
    client = MagicMock()

    # Table storage
    _tables: dict = {}

    def table(table_name: str):
        if table_name not in _tables:
            _tables[table_name] = create_mock_supabase_table(table_name)
        return _tables[table_name]()

    client.table = table

    return client


@pytest.fixture
def mock_supabase_client() -> MagicMock:
    """Create a mock Supabase client."""
    return create_mock_supabase_client()


@pytest.fixture
def org_repo(mock_supabase_client: MagicMock) -> OrganizationRepository:
    """Create an OrganizationRepository with mock Supabase client."""
    return OrganizationRepository(mock_supabase_client)


@pytest.fixture
def user_repo(mock_supabase_client: MagicMock) -> UserRepository:
    """Create a UserRepository with mock Supabase client."""
    return UserRepository(mock_supabase_client)


@pytest.fixture
def api_key_repo(mock_supabase_client: MagicMock) -> ApiKeyRepository:
    """Create an ApiKeyRepository with mock Supabase client."""
    return ApiKeyRepository(mock_supabase_client)


@pytest.fixture
def position_repo(mock_supabase_client: MagicMock) -> PositionRepository:
    """Create a PositionRepository with mock Supabase client."""
    return PositionRepository(mock_supabase_client)


@pytest.fixture
def test_app(
    org_repo: OrganizationRepository,
    user_repo: UserRepository,
    api_key_repo: ApiKeyRepository,
    position_repo: PositionRepository,
) -> FastAPI:
    """Create a test FastAPI application."""
    app = FastAPI()
    app.state.org_repo = org_repo
    app.state.user_repo = user_repo
    app.state.api_key_repo = api_key_repo
    app.state.position_repo = position_repo
    app.state.auth_enabled = False  # Disable auth for testing
    app.state.reload_api_keys = AsyncMock()  # Mock reload function
    app.include_router(router)
    return app


@pytest_asyncio.fixture
async def client(test_app: FastAPI) -> AsyncGenerator[AsyncClient, None]:
    """Create an async HTTP client for testing."""
    transport = ASGITransport(app=test_app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# =============================================================================
# Auth-enabled fixtures for testing authentication and authorization
# =============================================================================


@pytest.fixture
def jwt_service() -> JWTService:
    """Create a JWTService for testing."""
    return JWTService(secret=TEST_JWT_SECRET, expiry_hours=24)


@pytest.fixture
def test_api_keys() -> dict[str, APIKeyInfo]:
    """Create test API keys."""
    return {
        "sk-test-admin": APIKeyInfo(
            key="sk-test-admin", name="admin-key", rate_limit=100
        ),
        "sk-test-user": APIKeyInfo(
            key="sk-test-user", name="user-key", rate_limit=100
        ),
    }


@pytest.fixture
def test_app_auth_enabled(
    org_repo: OrganizationRepository,
    user_repo: UserRepository,
    api_key_repo: ApiKeyRepository,
    position_repo: PositionRepository,
    jwt_service: JWTService,
    test_api_keys: dict[str, APIKeyInfo],
) -> FastAPI:
    """Create a test FastAPI application with auth enabled."""
    app = FastAPI()
    app.state.org_repo = org_repo
    app.state.user_repo = user_repo
    app.state.api_key_repo = api_key_repo
    app.state.position_repo = position_repo
    app.state.auth_enabled = True
    app.state.jwt_service = jwt_service
    app.state.api_keys = test_api_keys
    app.state.reload_api_keys = AsyncMock()

    # Mock session_manager for session routes
    mock_session_manager = MagicMock()
    mock_session_manager.database = MagicMock()
    mock_session_manager.database.enabled = False  # Simulate Supabase disabled
    app.state.session_manager = mock_session_manager

    app.include_router(router)
    return app


@pytest_asyncio.fixture
async def client_auth_enabled(
    test_app_auth_enabled: FastAPI,
) -> AsyncGenerator[AsyncClient, None]:
    """Create an async HTTP client for auth-enabled testing."""
    transport = ASGITransport(app=test_app_auth_enabled)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def create_test_token(
    jwt_service: JWTService,
    user_id: str = "test-user",
    org_id: str = "test-org",
    permissions: list[str] | None = None,
) -> str:
    """Helper function to create a test JWT token."""
    if permissions is None:
        permissions = ["manage_sessions", "manage_context", "manage_users"]
    return jwt_service.create_token(
        user_id=user_id,
        org_id=org_id,
        permissions=permissions,
    )
