"""
App Permissions
================
Custom roles and permission mappings for your application.
Extends the base framework's RBAC system.

┌─────────────────────────────────────────────────────────┐
│  CUSTOMIZE ROLES & PERMISSIONS PER PROJECT              │
└─────────────────────────────────────────────────────────┘

The base framework provides: USER, ADMIN, SUPERUSER roles
and READ, WRITE, DELETE, ADMIN permissions.

Add app-specific roles and permissions here.

Example:
    class AppRole(str, Enum):
        MODERATOR = "moderator"
        EDITOR = "editor"

    class AppPermission(str, Enum):
        PUBLISH = "publish"
        MODERATE = "moderate"
"""

from enum import Enum


# ── Custom Roles ──────────────────────────────────────────────────────
class AppRole(str, Enum):
    """Add your app-specific roles here."""
    pass
    # MODERATOR = "moderator"
    # EDITOR = "editor"


# ── Custom Permissions ────────────────────────────────────────────────
class AppPermission(str, Enum):
    """Add your app-specific permissions here."""
    pass
    # PUBLISH = "publish"
    # MODERATE = "moderate"


# ── Custom Role -> Permission Mappings ────────────────────────────────
# These get merged with the base framework's ROLE_PERMISSIONS
APP_ROLE_PERMISSIONS: dict = {
    # AppRole.MODERATOR: {AppPermission.MODERATE, "read", "write"},
    # AppRole.EDITOR: {AppPermission.PUBLISH, "read", "write"},
}
