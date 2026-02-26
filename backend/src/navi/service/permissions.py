"""Permission constants for authorization."""

from enum import Enum


class Permission(str, Enum):
    """Available permissions for API access."""

    MANAGE_SESSIONS = "manage_sessions"
    MANAGE_CONTEXT = "manage_context"
    MANAGE_USERS = "manage_users"


ALL_PERMISSIONS = [p.value for p in Permission]
