"""Tests for JWT service."""

import time
from datetime import datetime, timedelta, timezone

import jwt
import pytest

from navi.service.jwt_service import JWTService


class TestJWTService:
    """Tests for JWTService class."""

    @pytest.fixture
    def jwt_service(self) -> JWTService:
        """Create a JWTService instance for testing."""
        return JWTService(secret="test-secret-key", expiry_hours=24)

    def test_create_token_basic(self, jwt_service: JWTService):
        """Test creating a basic JWT token."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],
        )

        assert token is not None
        assert isinstance(token, str)
        # JWT tokens have 3 parts separated by dots
        assert len(token.split(".")) == 3

    def test_create_token_with_api_key_id(self, jwt_service: JWTService):
        """Test creating a token with API key ID."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],
            api_key_id="key-789",
        )

        decoded = jwt_service.decode_token(token)
        assert decoded["api_key_id"] == "key-789"

    def test_create_token_multiple_permissions(self, jwt_service: JWTService):
        """Test creating a token with multiple permissions."""
        permissions = ["manage_sessions", "manage_context", "manage_users"]
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=permissions,
        )

        decoded = jwt_service.decode_token(token)
        assert decoded["permissions"] == permissions

    def test_decode_token_success(self, jwt_service: JWTService):
        """Test decoding a valid token."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions", "manage_context"],
        )

        decoded = jwt_service.decode_token(token)

        assert decoded["sub"] == "user-123"
        assert decoded["org_id"] == "org-456"
        assert decoded["permissions"] == ["manage_sessions", "manage_context"]
        assert "exp" in decoded
        assert "iat" in decoded

    def test_decode_token_invalid_signature(self, jwt_service: JWTService):
        """Test decoding a token with invalid signature."""
        # Create a token with a different secret
        other_service = JWTService(secret="other-secret", expiry_hours=24)
        token = other_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=["manage_sessions"],
        )

        with pytest.raises(jwt.InvalidSignatureError):
            jwt_service.decode_token(token)

    def test_decode_token_expired(self):
        """Test decoding an expired token."""
        # Create a service with very short expiry
        jwt_service = JWTService(secret="test-secret", expiry_hours=0)

        # Manually create an expired token
        payload = {
            "sub": "user-123",
            "org_id": "org-456",
            "permissions": ["manage_sessions"],
            "exp": datetime.now(timezone.utc) - timedelta(hours=1),
            "iat": datetime.now(timezone.utc) - timedelta(hours=2),
        }
        token = jwt.encode(payload, "test-secret", algorithm="HS256")

        with pytest.raises(jwt.ExpiredSignatureError):
            jwt_service.decode_token(token)

    def test_decode_token_malformed(self, jwt_service: JWTService):
        """Test decoding a malformed token."""
        with pytest.raises(jwt.InvalidTokenError):
            jwt_service.decode_token("not-a-valid-token")

    def test_get_expiry_seconds(self, jwt_service: JWTService):
        """Test get_expiry_seconds returns correct value."""
        assert jwt_service.get_expiry_seconds() == 24 * 3600

    def test_get_expiry_seconds_custom(self):
        """Test get_expiry_seconds with custom expiry."""
        service = JWTService(secret="test", expiry_hours=12)
        assert service.get_expiry_seconds() == 12 * 3600

    def test_token_expiry_is_in_future(self, jwt_service: JWTService):
        """Test that token expiry is correctly set in the future."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=[],
        )

        decoded = jwt_service.decode_token(token)
        exp_timestamp = decoded["exp"]
        now = datetime.now(timezone.utc).timestamp()

        # Expiry should be approximately 24 hours in the future
        expected_expiry = now + (24 * 3600)
        # Allow 10 seconds tolerance for test execution time
        assert abs(exp_timestamp - expected_expiry) < 10

    def test_token_issued_at_is_now(self, jwt_service: JWTService):
        """Test that token issued_at is set to current time."""
        before = datetime.now(timezone.utc).timestamp()
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=[],
        )
        after = datetime.now(timezone.utc).timestamp()

        decoded = jwt_service.decode_token(token)
        iat_timestamp = decoded["iat"]

        # Allow 1 second tolerance for test execution and timestamp rounding
        assert before - 1 <= iat_timestamp <= after + 1

    def test_empty_permissions_list(self, jwt_service: JWTService):
        """Test creating a token with empty permissions."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=[],
        )

        decoded = jwt_service.decode_token(token)
        assert decoded["permissions"] == []

    def test_none_api_key_id(self, jwt_service: JWTService):
        """Test that api_key_id is None by default."""
        token = jwt_service.create_token(
            user_id="user-123",
            org_id="org-456",
            permissions=[],
        )

        decoded = jwt_service.decode_token(token)
        assert decoded["api_key_id"] is None
