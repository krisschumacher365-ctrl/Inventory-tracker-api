"""
Authentication & Authorization
================================
OAuth2 + JWT implementation with:
- Short-lived access tokens (15 min)
- Refresh token rotation (single-use, detect theft)
- Argon2id password hashing (winner of PHC)
- Brute-force protection with account lockout

Schemas have been moved to app/schemas/__init__.py
"""

from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.connection import get_db
from app.models.user import User, RefreshToken, AuditLog
from app.schemas import TokenPayload
from app.security.encryption import generate_secure_token, hash_token

settings = get_settings()

# ── Password Hashing ─────────────────────────────────────────────────
pwd_context = CryptContext(
    schemes=["argon2", "bcrypt"],
    default="argon2",
    argon2__rounds=3,
    argon2__memory_cost=65536,  # 64MB
    argon2__parallelism=4,
    bcrypt__rounds=settings.BCRYPT_ROUNDS,
    deprecated="auto",
)

# ── OAuth2 Scheme ─────────────────────────────────────────────────────
oauth2_scheme = OAuth2PasswordBearer(tokenUrl=settings.OAUTH2_TOKEN_URL)


# ── Password Utilities ────────────────────────────────────────────────

def hash_password(password: str) -> str:
    """Hash a password using Argon2id."""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return pwd_context.verify(plain_password, hashed_password)


def password_needs_rehash(hashed_password: str) -> bool:
    """Check if the hash uses a deprecated algorithm and needs upgrading."""
    return pwd_context.needs_update(hashed_password)


# ── JWT Token Creation ────────────────────────────────────────────────

def create_access_token(user_id: str, token_version: int) -> tuple[str, int]:
    """
    Create a short-lived access token.
    Returns (token, expires_in_seconds).
    """
    expires_delta = timedelta(minutes=settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
    expire = datetime.now(timezone.utc) + expires_delta

    payload = {
        "sub": user_id,
        "exp": expire,
        "iat": datetime.now(timezone.utc),
        "type": "access",
        "ver": token_version,
    }

    token = jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    return token, int(expires_delta.total_seconds())


def create_refresh_token(user_id: str, token_version: int) -> tuple[str, str, datetime]:
    """
    Create a refresh token.
    Returns (raw_token, token_hash, expires_at).
    """
    raw_token = generate_secure_token(48)
    token_hash_value = hash_token(raw_token)
    expires_at = datetime.now(timezone.utc) + timedelta(days=settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)
    return raw_token, token_hash_value, expires_at


# ── JWT Token Verification ───────────────────────────────────────────

def decode_access_token(token: str) -> TokenPayload:
    """Decode and validate an access token."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        if payload.get("type") != "access":
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid token type",
            )
        return TokenPayload(**payload)
    except JWTError:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
            headers={"WWW-Authenticate": "Bearer"},
        )


# ── User Authentication ──────────────────────────────────────────────

async def authenticate_user(
    username: str,
    password: str,
    request: Request,
    db: AsyncSession,
) -> User:
    """
    Authenticate a user by username/email and password.
    Implements brute-force protection with account lockout.
    """
    stmt = select(User).where(
        (User.username == username.lower()) | (User.email == username.lower())
    )
    result = await db.execute(stmt)
    user = result.scalar_one_or_none()

    client_ip = request.client.host if request.client else "unknown"

    if user is None:
        pwd_context.dummy_verify()
        await _log_audit(db, None, "login_failed", client_ip, request, "User not found")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if user.is_locked():
        await _log_audit(db, user.id, "login_blocked", client_ip, request, "Account locked")
        raise HTTPException(
            status_code=status.HTTP_423_LOCKED,
            detail="Account temporarily locked due to too many failed attempts",
        )

    if not verify_password(password, user.hashed_password):
        new_attempts = user.failed_login_attempts + 1
        update_values = {"failed_login_attempts": new_attempts}

        if new_attempts >= settings.MAX_FAILED_LOGIN_ATTEMPTS:
            update_values["locked_until"] = datetime.now(timezone.utc) + timedelta(
                minutes=settings.ACCOUNT_LOCKOUT_MINUTES
            )
            await _log_audit(
                db, user.id, "account_locked", client_ip, request,
                f"Locked after {new_attempts} failed attempts"
            )

        await db.execute(update(User).where(User.id == user.id).values(**update_values))
        await db.commit()

        await _log_audit(db, user.id, "login_failed", client_ip, request, "Wrong password")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )

    if password_needs_rehash(user.hashed_password):
        await db.execute(
            update(User).where(User.id == user.id).values(
                hashed_password=hash_password(password)
            )
        )

    await db.execute(
        update(User).where(User.id == user.id).values(
            failed_login_attempts=0,
            locked_until=None,
            last_login=datetime.now(timezone.utc),
            last_login_ip=client_ip,
        )
    )
    await db.commit()

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    await _log_audit(db, user.id, "login_success", client_ip, request)
    return user


# ── Current User Dependency ──────────────────────────────────────────

async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """FastAPI dependency: extracts and validates the current user from the JWT."""
    payload = decode_access_token(token)

    result = await db.execute(select(User).where(User.id == payload.sub))
    user = result.scalar_one_or_none()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found",
        )

    if user.token_version != payload.ver:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token has been revoked",
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is disabled",
        )

    return user


async def require_superuser(
    current_user: User = Depends(get_current_user),
) -> User:
    """FastAPI dependency: ensures the user is a superuser."""
    if not current_user.is_superuser:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Insufficient permissions",
        )
    return current_user


# ── Audit Logging ────────────────────────────────────────────────────

async def _log_audit(
    db: AsyncSession,
    user_id: Optional[str],
    action: str,
    ip_address: str,
    request: Optional[Request] = None,
    details: Optional[str] = None,
    severity: str = "info",
):
    """Write an entry to the audit log."""
    user_agent = ""
    if request:
        user_agent = request.headers.get("user-agent", "")[:500]

    log_entry = AuditLog(
        user_id=user_id,
        action=action,
        ip_address=ip_address,
        user_agent=user_agent,
        details=details,
        severity=severity,
    )
    db.add(log_entry)
