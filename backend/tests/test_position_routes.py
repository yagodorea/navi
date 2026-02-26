"""Tests for position routes with organization and team scoping."""

from typing import Optional, List

from unittest.mock import MagicMock

import pytest
import pytest_asyncio

from navi.service.models.organization import OrganizationCreate, TeamCreate
from navi.service.permissions import Permission


def create_test_token_for_user(
    jwt_service, user_id: str = "test-user", permissions: Optional[List[str]] = None
) -> str:
    """Helper to create a test JWT token."""
    if permissions is None:
        permissions = ["manage_sessions", "manage_context", "manage_users"]
    return jwt_service.create_token(
        user_id=user_id,
        org_id="test-org",
        permissions=permissions,
    )


class TestPositionRoutesAuthDisabled:
    """Tests for position routes when authentication is disabled."""

    @pytest_asyncio.fixture
    async def setup_test_data(self, org_repo):
        """Create test organization and teams."""
        # Create a test organization
        org = await org_repo.create(
            OrganizationCreate(name="Test Org", size=100, website="https://test.com")
        )

        # Create test teams
        await org_repo.add_team(org.id, TeamCreate(name="Engineering"))
        await org_repo.add_team(org.id, TeamCreate(name="Sales"))

        # Reload org to get teams
        org = await org_repo.get(org.id)

        return {"org": org, "team_ids": [t.id for t in org.teams]}

    async def test_list_organization_positions_empty(
        self, client, setup_test_data
    ):
        """Test listing positions for an organization when none exist."""
        org_id = setup_test_data["org"].id

        response = await client.get(f"/organizations/{org_id}/positions")

        assert response.status_code == 200
        assert response.json() == []

    async def test_create_organization_level_position(
        self, client, setup_test_data
    ):
        """Test creating a position at the organization level (no team)."""
        org_id = setup_test_data["org"].id

        response = await client.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Software Engineer", "description": "General engineering role"},
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Software Engineer"
        assert data["description"] == "General engineering role"
        assert data["organization_id"] == org_id
        assert data["team_id"] is None
        assert "id" in data
        assert "created_at" in data
        # created_by is set to "anonymous" when auth is disabled (from auth module)
        assert data["created_by"] == "anonymous"

    async def test_create_team_scoped_position(self, client, setup_test_data):
        """Test creating a position scoped to a specific team."""
        org_id = setup_test_data["org"].id
        team_id = setup_test_data["team_ids"][0]

        response = await client.post(
            f"/organizations/{org_id}/positions",
            json={
                "name": "Senior Engineer",
                "description": "Senior engineering role",
                "team_id": team_id,
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Senior Engineer"
        assert data["description"] == "Senior engineering role"
        assert data["organization_id"] == org_id
        assert data["team_id"] == team_id

    async def test_create_position_without_name_fails(
        self, client, setup_test_data
    ):
        """Test that creating a position without a name fails validation."""
        org_id = setup_test_data["org"].id

        response = await client.post(
            f"/organizations/{org_id}/positions",
            json={"description": "No name provided"},
        )

        assert response.status_code == 422  # Validation error

    async def test_list_organization_positions_filtered(
        self, client, setup_test_data
    ):
        """Test that listing positions only returns positions for that organization."""
        org_id = setup_test_data["org"].id

        # Create positions for this org
        await client.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Position 1"},
        )

        # Create another org with a position
        other_org = await client.post(
            "/organizations",
            json={"name": "Other Org"},
        )
        other_org_id = other_org.json()["id"]

        await client.post(
            f"/organizations/{other_org_id}/positions",
            json={"name": "Other Position"},
        )

        # List positions for first org
        response = await client.get(f"/organizations/{org_id}/positions")

        assert response.status_code == 200
        positions = response.json()
        assert len(positions) == 1
        assert positions[0]["name"] == "Position 1"
        assert positions[0]["organization_id"] == org_id

    async def test_list_all_positions(self, client, setup_test_data):
        """Test listing all positions across all organizations."""
        org_id = setup_test_data["org"].id

        # Create positions
        await client.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Position 1", "team_id": setup_test_data["team_ids"][0]},
        )
        await client.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Position 2"},
        )

        response = await client.get("/positions")

        assert response.status_code == 200
        positions = response.json()
        assert len(positions) == 2

    async def test_delete_position(self, client, setup_test_data):
        """Test deleting a position."""
        org_id = setup_test_data["org"].id

        # Create a position
        create_response = await client.post(
            f"/organizations/{org_id}/positions",
            json={"name": "To Be Deleted"},
        )
        position_id = create_response.json()["id"]

        # Delete the position
        delete_response = await client.delete(f"/positions/{position_id}")

        assert delete_response.status_code == 200
        assert delete_response.json()["deleted"] is True

        # Verify it's gone
        list_response = await client.get(f"/organizations/{org_id}/positions")
        assert len(list_response.json()) == 0

    async def test_delete_nonexistent_position_returns_404(self, client):
        """Test that deleting a non-existent position returns 404."""
        response = await client.delete(
            "/positions/00000000-0000-0000-0000-000000000000"
        )

        assert response.status_code == 404


class TestPositionRoutesAuthEnabled:
    """Tests for position routes with authentication enabled."""

    @pytest_asyncio.fixture
    async def setup_test_data(self, org_repo):
        """Create test organization and teams."""
        # Create a test organization
        org = await org_repo.create(
            OrganizationCreate(name="Test Org", size=100, website="https://test.com")
        )

        # Create test teams
        await org_repo.add_team(org.id, TeamCreate(name="Engineering"))
        await org_repo.add_team(org.id, TeamCreate(name="Sales"))

        # Reload org to get teams
        org = await org_repo.get(org.id)

        return {"org": org, "team_ids": [t.id for t in org.teams]}

    async def test_create_position_succeeds_with_valid_token(
        self, client_auth_enabled, setup_test_data, jwt_service
    ):
        """Test creating a position with valid JWT token."""
        org_id = setup_test_data["org"].id
        token = create_test_token_for_user(jwt_service)

        response = await client_auth_enabled.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Software Engineer"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["name"] == "Software Engineer"

    async def test_position_created_by_is_set_from_jwt(
        self, client_auth_enabled, setup_test_data, jwt_service
    ):
        """Test that created_by field is set from JWT token."""
        org_id = setup_test_data["org"].id
        token = create_test_token_for_user(jwt_service, user_id="user-123")

        response = await client_auth_enabled.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Test Position"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 200
        assert response.json()["created_by"] == "user-123"

    async def test_unauthenticated_request_fails(
        self, client_auth_enabled, setup_test_data
    ):
        """Test that unauthenticated requests fail when auth is enabled."""
        org_id = setup_test_data["org"].id

        response = await client_auth_enabled.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Should Fail"},
        )

        assert response.status_code == 401


class TestPositionRoutesPermissions:
    """Tests for position endpoint permissions."""

    @pytest_asyncio.fixture
    async def setup_test_data(self, org_repo):
        """Create test organization and teams."""
        org = await org_repo.create(
            OrganizationCreate(name="Test Org", size=100, website="https://test.com")
        )
        await org_repo.add_team(org.id, TeamCreate(name="Engineering"))
        org = await org_repo.get(org.id)
        return {"org": org, "team_ids": [t.id for t in org.teams]}

    async def test_create_position_requires_manage_context_permission(
        self, client_auth_enabled, setup_test_data, jwt_service
    ):
        """Test that creating a position requires manage_context permission."""
        org_id = setup_test_data["org"].id

        # Token without manage_context permission
        token = create_test_token_for_user(
            jwt_service, permissions=["manage_sessions", "manage_users"]
        )

        response = await client_auth_enabled.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Should Fail"},
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403

    async def test_list_positions_requires_manage_context_permission(
        self, client_auth_enabled, jwt_service
    ):
        """Test that listing positions requires manage_context permission."""
        token = create_test_token_for_user(
            jwt_service, permissions=["manage_sessions"]
        )

        response = await client_auth_enabled.get(
            "/positions",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403

    async def test_list_organization_positions_requires_manage_context(
        self, client_auth_enabled, setup_test_data, jwt_service
    ):
        """Test that listing org positions requires manage_context permission."""
        org_id = setup_test_data["org"].id
        token = create_test_token_for_user(
            jwt_service, permissions=["manage_sessions"]
        )

        response = await client_auth_enabled.get(
            f"/organizations/{org_id}/positions",
            headers={"Authorization": f"Bearer {token}"},
        )

        assert response.status_code == 403

    async def test_delete_position_requires_manage_context_permission(
        self, client_auth_enabled, setup_test_data, jwt_service
    ):
        """Test that deleting a position requires manage_context permission."""
        org_id = setup_test_data["org"].id

        # First create a position with full permissions
        admin_token = create_test_token_for_user(jwt_service)
        create_response = await client_auth_enabled.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Test Position"},
            headers={"Authorization": f"Bearer {admin_token}"},
        )
        position_id = create_response.json()["id"]

        # Try to delete with insufficient permissions
        limited_token = create_test_token_for_user(
            jwt_service, permissions=["manage_sessions", "manage_users"]
        )

        response = await client_auth_enabled.delete(
            f"/positions/{position_id}",
            headers={"Authorization": f"Bearer {limited_token}"},
        )

        assert response.status_code == 403

    async def test_manage_context_permission_allows_operations(
        self, client_auth_enabled, setup_test_data, jwt_service
    ):
        """Test that manage_context permission allows all position operations."""
        org_id = setup_test_data["org"].id
        token = create_test_token_for_user(jwt_service)

        # Create
        create_response = await client_auth_enabled.post(
            f"/organizations/{org_id}/positions",
            json={"name": "Test Position", "team_id": setup_test_data["team_ids"][0]},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert create_response.status_code == 200
        position_id = create_response.json()["id"]

        # List
        list_response = await client_auth_enabled.get(
            f"/organizations/{org_id}/positions",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert list_response.status_code == 200
        assert len(list_response.json()) == 1

        # Delete
        delete_response = await client_auth_enabled.delete(
            f"/positions/{position_id}",
            headers={"Authorization": f"Bearer {token}"},
        )
        assert delete_response.status_code == 200
