"""Tests for entity CRUD operations."""

import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

pytestmark = pytest.mark.asyncio


class TestOrganizations:
    """Tests for Organization CRUD endpoints."""

    async def test_create_organization(self, client: AsyncClient):
        """Test creating a new organization."""
        response = await client.post(
            "/organizations",
            json={"name": "Acme Corp", "size": 100, "website": "https://acme.com"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Acme Corp"
        assert data["size"] == 100
        assert data["website"] == "https://acme.com"
        assert "id" in data
        assert "created_at" in data
        assert data["teams"] == []

    async def test_create_organization_minimal(self, client: AsyncClient):
        """Test creating organization with only required fields."""
        response = await client.post(
            "/organizations",
            json={"name": "Minimal Org"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Minimal Org"
        assert data["size"] is None
        assert data["website"] is None

    async def test_get_organization(self, client: AsyncClient):
        """Test getting an organization by ID."""
        # Create organization first
        create_response = await client.post(
            "/organizations",
            json={"name": "Test Org"},
        )
        org_id = create_response.json()["id"]

        # Get the organization
        response = await client.get(f"/organizations/{org_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == org_id
        assert data["name"] == "Test Org"

    async def test_get_organization_not_found(self, client: AsyncClient):
        """Test getting a non-existent organization."""
        response = await client.get("/organizations/non-existent-id")
        assert response.status_code == 404
        assert response.json()["detail"] == "Organization not found"

    async def test_list_organizations(self, client: AsyncClient):
        """Test listing organizations."""
        # Create some organizations
        await client.post("/organizations", json={"name": "Org 1"})
        await client.post("/organizations", json={"name": "Org 2"})

        response = await client.get("/organizations")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 2

    async def test_list_organizations_pagination(self, client: AsyncClient):
        """Test listing organizations with pagination."""
        response = await client.get("/organizations?limit=1&skip=0")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    async def test_update_organization(self, client: AsyncClient):
        """Test updating an organization."""
        # Create organization first
        create_response = await client.post(
            "/organizations",
            json={"name": "Original Name"},
        )
        org_id = create_response.json()["id"]

        # Update the organization
        response = await client.put(
            f"/organizations/{org_id}",
            json={"name": "Updated Name", "size": 50},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Name"
        assert data["size"] == 50

    async def test_update_organization_not_found(self, client: AsyncClient):
        """Test updating a non-existent organization."""
        response = await client.put(
            "/organizations/non-existent-id",
            json={"name": "New Name"},
        )
        assert response.status_code == 404

    async def test_delete_organization(self, client: AsyncClient):
        """Test deleting an organization."""
        # Create organization first
        create_response = await client.post(
            "/organizations",
            json={"name": "To Delete"},
        )
        org_id = create_response.json()["id"]

        # Delete the organization
        response = await client.delete(f"/organizations/{org_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["deleted"] is True
        assert data["id"] == org_id

        # Verify it's deleted
        get_response = await client.get(f"/organizations/{org_id}")
        assert get_response.status_code == 404

    async def test_delete_organization_not_found(self, client: AsyncClient):
        """Test deleting a non-existent organization."""
        response = await client.delete("/organizations/non-existent-id")
        assert response.status_code == 404


class TestTeams:
    """Tests for Team endpoints (embedded in Organization)."""

    async def test_add_team(self, client: AsyncClient):
        """Test adding a team to an organization."""
        # Create organization first
        create_response = await client.post(
            "/organizations",
            json={"name": "Org with Teams"},
        )
        org_id = create_response.json()["id"]

        # Add a team
        response = await client.post(
            f"/organizations/{org_id}/teams",
            json={"name": "Engineering"},
        )
        assert response.status_code == 200
        data = response.json()
        assert len(data["teams"]) == 1
        assert data["teams"][0]["name"] == "Engineering"

    async def test_add_multiple_teams(self, client: AsyncClient):
        """Test adding multiple teams to an organization."""
        # Create organization first
        create_response = await client.post(
            "/organizations",
            json={"name": "Org with Multiple Teams"},
        )
        org_id = create_response.json()["id"]

        # Add teams
        await client.post(
            f"/organizations/{org_id}/teams", json={"name": "Engineering"}
        )
        response = await client.post(
            f"/organizations/{org_id}/teams", json={"name": "Sales"}
        )

        assert response.status_code == 200
        data = response.json()
        assert len(data["teams"]) == 2

    async def test_add_team_org_not_found(self, client: AsyncClient):
        """Test adding a team to a non-existent organization."""
        response = await client.post(
            "/organizations/non-existent-id/teams",
            json={"name": "Team"},
        )
        assert response.status_code == 404

    async def test_remove_team(self, client: AsyncClient):
        """Test removing a team from an organization."""
        # Create organization and add team
        create_response = await client.post(
            "/organizations",
            json={"name": "Org to Remove Team"},
        )
        org_id = create_response.json()["id"]
        await client.post(f"/organizations/{org_id}/teams", json={"name": "ToRemove"})

        # Remove the team
        response = await client.delete(f"/organizations/{org_id}/teams/ToRemove")
        assert response.status_code == 200
        data = response.json()
        assert len(data["teams"]) == 0

    async def test_remove_team_org_not_found(self, client: AsyncClient):
        """Test removing a team from a non-existent organization."""
        response = await client.delete("/organizations/non-existent-id/teams/TeamName")
        assert response.status_code == 404


class TestUsers:
    """Tests for User CRUD endpoints."""

    async def test_create_user(self, client: AsyncClient):
        """Test creating a new user."""
        # Create organization first
        org_response = await client.post(
            "/organizations",
            json={"name": "User Org"},
        )
        org_id = org_response.json()["id"]

        response = await client.post(
            "/users",
            json={
                "name": "John Doe",
                "email": "john@example.com",
                "org_id": org_id,
                "team_id": "Engineering",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "John Doe"
        assert data["email"] == "john@example.com"
        assert data["org_id"] == org_id
        assert data["team_id"] == "Engineering"
        assert "id" in data
        assert "created_at" in data

    async def test_create_user_minimal(self, client: AsyncClient):
        """Test creating user with only required fields."""
        response = await client.post(
            "/users",
            json={
                "name": "Jane Doe",
                "email": "jane@example.com",
                "org_id": "some-org-id",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["team_id"] is None

    async def test_get_user(self, client: AsyncClient):
        """Test getting a user by ID."""
        # Create user first
        create_response = await client.post(
            "/users",
            json={
                "name": "Get Test",
                "email": "get@test.com",
                "org_id": "test-org",
            },
        )
        user_id = create_response.json()["id"]

        response = await client.get(f"/users/{user_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == user_id
        assert data["name"] == "Get Test"

    async def test_get_user_not_found(self, client: AsyncClient):
        """Test getting a non-existent user."""
        response = await client.get("/users/non-existent-id")
        assert response.status_code == 404
        assert response.json()["detail"] == "User not found"

    async def test_list_users(self, client: AsyncClient):
        """Test listing users."""
        # Create some users
        await client.post(
            "/users",
            json={"name": "User 1", "email": "user1@test.com", "org_id": "org-1"},
        )
        await client.post(
            "/users",
            json={"name": "User 2", "email": "user2@test.com", "org_id": "org-1"},
        )

        response = await client.get("/users")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 2

    async def test_list_users_filter_by_org(self, client: AsyncClient):
        """Test listing users filtered by organization."""
        # Create users in different orgs
        await client.post(
            "/users",
            json={
                "name": "Org1 User",
                "email": "org1@test.com",
                "org_id": "filter-org-1",
            },
        )
        await client.post(
            "/users",
            json={
                "name": "Org2 User",
                "email": "org2@test.com",
                "org_id": "filter-org-2",
            },
        )

        response = await client.get("/users?org_id=filter-org-1")
        assert response.status_code == 200
        data = response.json()
        assert all(user["org_id"] == "filter-org-1" for user in data)

    async def test_update_user(self, client: AsyncClient):
        """Test updating a user."""
        # Create user first
        create_response = await client.post(
            "/users",
            json={"name": "Original", "email": "original@test.com", "org_id": "org"},
        )
        user_id = create_response.json()["id"]

        response = await client.put(
            f"/users/{user_id}",
            json={"name": "Updated Name"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Name"

    async def test_update_user_not_found(self, client: AsyncClient):
        """Test updating a non-existent user."""
        response = await client.put(
            "/users/non-existent-id",
            json={"name": "New Name"},
        )
        assert response.status_code == 404

    async def test_delete_user(self, client: AsyncClient):
        """Test deleting a user."""
        # Create user first
        create_response = await client.post(
            "/users",
            json={"name": "To Delete", "email": "delete@test.com", "org_id": "org"},
        )
        user_id = create_response.json()["id"]

        response = await client.delete(f"/users/{user_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["deleted"] is True
        assert data["id"] == user_id

    async def test_delete_user_not_found(self, client: AsyncClient):
        """Test deleting a non-existent user."""
        response = await client.delete("/users/non-existent-id")
        assert response.status_code == 404


class TestApiKeys:
    """Tests for ApiKey CRUD endpoints."""

    async def test_create_api_key(self, client: AsyncClient):
        """Test creating a new API key."""
        response = await client.post(
            "/api-keys",
            json={
                "user_id": "user-123",
                "org_id": "org-456",
                "permissions": ["read", "write"],
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["user_id"] == "user-123"
        assert data["org_id"] == "org-456"
        assert data["permissions"] == ["read", "write"]
        assert data["value"].startswith("sk-")
        assert "id" in data
        assert "created_at" in data

    async def test_create_api_key_minimal(self, client: AsyncClient):
        """Test creating API key with only required fields."""
        response = await client.post(
            "/api-keys",
            json={"user_id": "user-789", "org_id": "org-789"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["permissions"] == []

    async def test_get_api_key(self, client: AsyncClient):
        """Test getting an API key by ID."""
        # Create key first
        create_response = await client.post(
            "/api-keys",
            json={"user_id": "user", "org_id": "org"},
        )
        key_id = create_response.json()["id"]

        response = await client.get(f"/api-keys/{key_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == key_id

    async def test_get_api_key_not_found(self, client: AsyncClient):
        """Test getting a non-existent API key."""
        response = await client.get("/api-keys/non-existent-id")
        assert response.status_code == 404
        assert response.json()["detail"] == "API key not found"

    async def test_list_api_keys(self, client: AsyncClient):
        """Test listing API keys."""
        # Create some keys
        await client.post(
            "/api-keys",
            json={"user_id": "user1", "org_id": "org1"},
        )
        await client.post(
            "/api-keys",
            json={"user_id": "user2", "org_id": "org1"},
        )

        response = await client.get("/api-keys")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 2

    async def test_list_api_keys_filter_by_org(self, client: AsyncClient):
        """Test listing API keys filtered by organization."""
        await client.post(
            "/api-keys",
            json={"user_id": "user", "org_id": "filter-org-a"},
        )
        await client.post(
            "/api-keys",
            json={"user_id": "user", "org_id": "filter-org-b"},
        )

        response = await client.get("/api-keys?org_id=filter-org-a")
        assert response.status_code == 200
        data = response.json()
        assert all(key["org_id"] == "filter-org-a" for key in data)

    async def test_list_api_keys_filter_by_user(self, client: AsyncClient):
        """Test listing API keys filtered by user."""
        await client.post(
            "/api-keys",
            json={"user_id": "filter-user-x", "org_id": "org"},
        )
        await client.post(
            "/api-keys",
            json={"user_id": "filter-user-y", "org_id": "org"},
        )

        response = await client.get("/api-keys?user_id=filter-user-x")
        assert response.status_code == 200
        data = response.json()
        assert all(key["user_id"] == "filter-user-x" for key in data)

    async def test_delete_api_key(self, client: AsyncClient):
        """Test deleting (revoking) an API key."""
        # Create key first
        create_response = await client.post(
            "/api-keys",
            json={"user_id": "user", "org_id": "org"},
        )
        key_id = create_response.json()["id"]

        response = await client.delete(f"/api-keys/{key_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["deleted"] is True
        assert data["id"] == key_id

    async def test_delete_api_key_not_found(self, client: AsyncClient):
        """Test deleting a non-existent API key."""
        response = await client.delete("/api-keys/non-existent-id")
        assert response.status_code == 404


class TestPositions:
    """Tests for Position CRUD endpoints."""

    async def test_create_position(self, client: AsyncClient):
        """Test creating a new position."""
        response = await client.post(
            "/positions",
            json={
                "name": "Software Engineer",
                "description": "Develops software applications",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Software Engineer"
        assert data["description"] == "Develops software applications"
        assert "id" in data
        assert "created_at" in data

    async def test_create_position_minimal(self, client: AsyncClient):
        """Test creating position with only required fields."""
        response = await client.post(
            "/positions",
            json={"name": "Product Manager"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Product Manager"
        assert data["description"] is None

    async def test_get_position(self, client: AsyncClient):
        """Test getting a position by ID."""
        # Create position first
        create_response = await client.post(
            "/positions",
            json={"name": "Designer"},
        )
        position_id = create_response.json()["id"]

        response = await client.get(f"/positions/{position_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == position_id
        assert data["name"] == "Designer"

    async def test_get_position_not_found(self, client: AsyncClient):
        """Test getting a non-existent position."""
        response = await client.get("/positions/non-existent-id")
        assert response.status_code == 404
        assert response.json()["detail"] == "Position not found"

    async def test_list_positions(self, client: AsyncClient):
        """Test listing positions."""
        # Create some positions
        await client.post("/positions", json={"name": "Position 1"})
        await client.post("/positions", json={"name": "Position 2"})

        response = await client.get("/positions")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)
        assert len(data) >= 2

    async def test_list_positions_pagination(self, client: AsyncClient):
        """Test listing positions with pagination."""
        response = await client.get("/positions?limit=1&skip=0")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    async def test_update_position(self, client: AsyncClient):
        """Test updating a position."""
        # Create position first
        create_response = await client.post(
            "/positions",
            json={"name": "Original Position"},
        )
        position_id = create_response.json()["id"]

        response = await client.put(
            f"/positions/{position_id}",
            json={"name": "Updated Position", "description": "New description"},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["name"] == "Updated Position"
        assert data["description"] == "New description"

    async def test_update_position_not_found(self, client: AsyncClient):
        """Test updating a non-existent position."""
        response = await client.put(
            "/positions/non-existent-id",
            json={"name": "New Name"},
        )
        assert response.status_code == 404

    async def test_delete_position(self, client: AsyncClient):
        """Test deleting a position."""
        # Create position first
        create_response = await client.post(
            "/positions",
            json={"name": "To Delete"},
        )
        position_id = create_response.json()["id"]

        response = await client.delete(f"/positions/{position_id}")
        assert response.status_code == 200
        data = response.json()
        assert data["deleted"] is True
        assert data["id"] == position_id

    async def test_delete_position_not_found(self, client: AsyncClient):
        """Test deleting a non-existent position."""
        response = await client.delete("/positions/non-existent-id")
        assert response.status_code == 404


class TestDatabaseDisabled:
    """Tests for behavior when Supabase is disabled."""

    async def test_endpoints_return_501_when_db_disabled(self, test_app: FastAPI):
        """Test that endpoints return 501 when database is not enabled."""
        from navi.service.repositories import (
            OrganizationRepository,
            UserRepository,
            ApiKeyRepository,
            PositionRepository,
        )

        # Replace with disabled repositories
        test_app.state.org_repo = OrganizationRepository(None)
        test_app.state.user_repo = UserRepository(None)
        test_app.state.api_key_repo = ApiKeyRepository(None)
        test_app.state.position_repo = PositionRepository(None)

        transport = ASGITransport(app=test_app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            # Test each entity type
            response = await client.get("/organizations")
            assert response.status_code == 501
            assert "Supabase" in response.json()["detail"]

            response = await client.get("/users")
            assert response.status_code == 501

            response = await client.get("/api-keys")
            assert response.status_code == 501

            response = await client.get("/positions")
            assert response.status_code == 501
