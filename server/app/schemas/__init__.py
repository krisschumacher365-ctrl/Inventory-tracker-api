"""
Pydantic Schemas — Auth
========================
Request/response schemas for authentication endpoints.
Separated from auth logic so apps can extend them.
"""

from datetime import datetime

from pydantic import BaseModel, EmailStr, field_validator

from app.config import get_settings

settings = get_settings()


# ── Token Schemas ─────────────────────────────────────────────────────

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class TokenPayload(BaseModel):
    sub: str  # user_id
    exp: datetime
    iat: datetime
    type: str  # "access" or "refresh"
    ver: int  # token_version — for revocation


class RefreshRequest(BaseModel):
    refresh_token: str


# ── User Schemas ──────────────────────────────────────────────────────

class UserCreate(BaseModel):
    email: EmailStr
    username: str
    password: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, v: str) -> str:
        if len(v) < 3 or len(v) > 50:
            raise ValueError("Username must be 3-50 characters")
        if not v.replace("_", "").isalnum():
            raise ValueError("Username must be alphanumeric (underscores allowed)")
        return v.lower().strip()

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        errors = []
        if len(v) < settings.PASSWORD_MIN_LENGTH:
            errors.append(f"at least {settings.PASSWORD_MIN_LENGTH} characters")
        if settings.PASSWORD_REQUIRE_UPPERCASE and not any(c.isupper() for c in v):
            errors.append("an uppercase letter")
        if settings.PASSWORD_REQUIRE_LOWERCASE and not any(c.islower() for c in v):
            errors.append("a lowercase letter")
        if settings.PASSWORD_REQUIRE_DIGIT and not any(c.isdigit() for c in v):
            errors.append("a digit")
        if settings.PASSWORD_REQUIRE_SPECIAL and not any(c in "!@#$%^&*()_+-=[]{}|;:',.<>?/`~" for c in v):
            errors.append("a special character")
        if errors:
            raise ValueError(f"Password must contain: {', '.join(errors)}")
        return v


class UserLogin(BaseModel):
    username: str
    password: str


class UserResponse(BaseModel):
    id: str
    email: str
    username: str
    is_verified: bool
    created_at: datetime | None = None

    class Config:
        from_attributes = True
