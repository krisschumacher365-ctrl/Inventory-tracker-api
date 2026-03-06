"""
Authentication Routes
=====================
Endpoints for registration, login, token refresh, and logout.
All designed for Flutter mobile app consumption.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.connection import get_db
from app.models.user import User, RefreshToken, AuditLog
from app.schemas import UserCreate, TokenResponse
from app.security.auth import (
    hash_password,
    authenticate_user,
    create_access_token,
    create_refresh_token,
    get_current_user,
)
from app.security.encryption import hash_token

settings = get_settings()

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


# ── Register ──────────────────────────────────────────────────────────

@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Create a new user account.
    Password is validated by the UserCreate schema (length, complexity).
    """
    # Check if user already exists (check both email and username)
    existing = await db.execute(
        select(User).where(
            (User.email == user_data.email.lower()) |
            (User.username == user_data.username.lower())
        )
    )
    if existing.scalar_one_or_none():
        # Don't reveal WHICH field is taken (prevents enumeration)
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with these credentials already exists",
        )

    # Create user
    new_user = User(
        email=user_data.email.lower(),
        username=user_data.username.lower(),
        hashed_password=hash_password(user_data.password),
        is_active=True,
        is_verified=False,
    )
    db.add(new_user)

    # Audit log
    client_ip = request.client.host if request.client else "unknown"
    db.add(AuditLog(
        user_id=new_user.id,
        action="register",
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent", "")[:500],
    ))

    await db.commit()

    return {
        "message": "Account created successfully",
        "user_id": new_user.id,
    }


# ── Login (OAuth2 Password Flow) ─────────────────────────────────────

@router.post("/token", response_model=TokenResponse)
async def login(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
):
    """
    OAuth2 password flow: exchange username+password for tokens.
    Returns a short-lived access token + single-use refresh token.
    """
    user = await authenticate_user(
        username=form_data.username,
        password=form_data.password,
        request=request,
        db=db,
    )

    # Create tokens
    access_token, expires_in = create_access_token(user.id, user.token_version)
    raw_refresh, refresh_hash, refresh_expires = create_refresh_token(user.id, user.token_version)

    # Store refresh token hash in DB
    client_ip = request.client.host if request.client else "unknown"
    db_refresh = RefreshToken(
        user_id=user.id,
        token_hash=refresh_hash,
        expires_at=refresh_expires,
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent", "")[:500],
    )
    db.add(db_refresh)
    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=expires_in,
    )


# ── Refresh Token ─────────────────────────────────────────────────────

@router.post("/refresh", response_model=TokenResponse)
async def refresh_tokens(
    request: Request,
    refresh_token: str = "",
    db: AsyncSession = Depends(get_db),
):
    """
    Exchange a refresh token for new access + refresh tokens.
    
    SECURITY: Implements token rotation — each refresh token is single-use.
    If a refresh token is reused, ALL tokens for that user are revoked
    (this detects token theft).
    """
    if not refresh_token:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Refresh token required",
        )

    token_hash_value = hash_token(refresh_token)

    # Find the stored refresh token
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == token_hash_value)
    )
    stored_token = result.scalar_one_or_none()

    if stored_token is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token",
        )

    # ── THEFT DETECTION ──────────────────────────────────────────────
    # If the token was already used (revoked), someone stole it.
    # Revoke ALL tokens for this user as a safety measure.
    if stored_token.is_revoked:
        await db.execute(
            update(RefreshToken)
            .where(RefreshToken.user_id == stored_token.user_id)
            .values(is_revoked=True)
        )
        # Also increment token_version to invalidate all access tokens
        await db.execute(
            update(User)
            .where(User.id == stored_token.user_id)
            .values(token_version=User.token_version + 1)
        )
        await db.commit()

        client_ip = request.client.host if request.client else "unknown"
        db.add(AuditLog(
            user_id=stored_token.user_id,
            action="token_theft_detected",
            ip_address=client_ip,
            severity="critical",
            details="Reused refresh token detected — all tokens revoked",
        ))
        await db.commit()

        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Security alert: token reuse detected. All sessions revoked.",
        )

    # Check expiration (handle both naive and aware datetimes from SQLite)
    expires_at = stored_token.expires_at
    now = datetime.now(timezone.utc)
    if expires_at.tzinfo is None:
        expires_at = expires_at.replace(tzinfo=timezone.utc)
    if expires_at < now:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired",
        )

    # Get user
    result = await db.execute(select(User).where(User.id == stored_token.user_id))
    user = result.scalar_one_or_none()

    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or disabled",
        )

    # ── TOKEN ROTATION ───────────────────────────────────────────────
    # Revoke old refresh token
    stored_token.is_revoked = True

    # Issue new tokens
    access_token, expires_in = create_access_token(user.id, user.token_version)
    raw_refresh, new_refresh_hash, refresh_expires = create_refresh_token(user.id, user.token_version)

    # Store new refresh token
    client_ip = request.client.host if request.client else "unknown"
    new_db_refresh = RefreshToken(
        user_id=user.id,
        token_hash=new_refresh_hash,
        expires_at=refresh_expires,
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent", "")[:500],
    )
    db.add(new_db_refresh)

    # Link old token to new one (for audit trail)
    stored_token.replaced_by = new_db_refresh.id

    await db.commit()

    return TokenResponse(
        access_token=access_token,
        refresh_token=raw_refresh,
        expires_in=expires_in,
    )


# ── Logout ────────────────────────────────────────────────────────────

@router.post("/logout")
async def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """
    Logout: revokes all refresh tokens for the user and increments
    the token version (invalidating all existing access tokens).
    """
    # Revoke all refresh tokens
    await db.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == current_user.id)
        .values(is_revoked=True)
    )

    # Increment token version to invalidate access tokens
    await db.execute(
        update(User)
        .where(User.id == current_user.id)
        .values(token_version=User.token_version + 1)
    )

    client_ip = request.client.host if request.client else "unknown"
    db.add(AuditLog(
        user_id=current_user.id,
        action="logout",
        ip_address=client_ip,
        user_agent=request.headers.get("user-agent", "")[:500],
    ))

    await db.commit()

    return {"message": "Logged out successfully"}


# ── User Info ─────────────────────────────────────────────────────────

@router.get("/me")
async def get_me(current_user: User = Depends(get_current_user)):
    """Return current user's profile (non-sensitive fields only)."""
    return {
        "id": current_user.id,
        "email": current_user.email,
        "username": current_user.username,
        "is_verified": current_user.is_verified,
        "created_at": current_user.created_at.isoformat() if current_user.created_at else None,
    }
