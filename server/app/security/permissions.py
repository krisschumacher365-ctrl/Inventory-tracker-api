"""
Permissions & RBAC
==================
Role-based access control for fine-grained authorization.
"""

from enum import Enum
from functools import wraps
from typing import Callable

from fastapi import HTTPException, status

from app.models.user import User


class Role(str, Enum):
    USER = "user"
    ADMIN = "admin"
    SUPERUSER = "superuser"


class Permission(str, Enum):
    READ = "read"
    WRITE = "write"
    DELETE = "delete"
    ADMIN = "admin"


# Role -> permissions mapping
ROLE_PERMISSIONS: dict[Role, set[Permission]] = {
    Role.USER: {Permission.READ},
    Role.ADMIN: {Permission.READ, Permission.WRITE, Permission.DELETE},
    Role.SUPERUSER: {Permission.READ, Permission.WRITE, Permission.DELETE, Permission.ADMIN},
}


def check_permission(user: User, required_permission: Permission) -> bool:
    """Check if a user has a specific permission."""
    if user.is_superuser:
        return True  # Superusers bypass all checks

    role = Role.ADMIN if user.is_superuser else Role.USER
    user_permissions = ROLE_PERMISSIONS.get(role, set())
    return required_permission in user_permissions


def require_permission(permission: Permission):
    """
    Decorator for route handlers that require a specific permission.
    The route must have a `current_user` parameter.
    """
    def decorator(func: Callable):
        @wraps(func)
        async def wrapper(*args, current_user: User, **kwargs):
            if not check_permission(current_user, permission):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=f"Missing required permission: {permission.value}",
                )
            return await func(*args, current_user=current_user, **kwargs)
        return wrapper
    return decorator
