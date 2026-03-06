"""
User Model
==========
Stores user credentials and security state.
Passwords are NEVER stored in plaintext — only argon2/bcrypt hashes.
"""

from sqlalchemy import Column, String, Boolean, Integer, DateTime
from datetime import datetime, timezone

from app.models.base import Base, TimestampMixin, UUIDMixin


class User(Base, UUIDMixin, TimestampMixin):
    __tablename__ = "users"

    # ── Identity ─────────────────────────────────────────────────────
    email = Column(String(255), unique=True, nullable=False, index=True)
    username = Column(String(100), unique=True, nullable=False, index=True)

    # ── Authentication ───────────────────────────────────────────────
    hashed_password = Column(String(255), nullable=False)

    # ── Security State ───────────────────────────────────────────────
    is_active = Column(Boolean, default=True, nullable=False)
    is_verified = Column(Boolean, default=False, nullable=False)
    is_superuser = Column(Boolean, default=False, nullable=False)

    # ── Brute-force Protection ───────────────────────────────────────
    failed_login_attempts = Column(Integer, default=0, nullable=False)
    locked_until = Column(DateTime(timezone=True), nullable=True)
    last_login = Column(DateTime(timezone=True), nullable=True)
    last_login_ip = Column(String(45), nullable=True)  # IPv6 max length

    # ── Token Revocation ─────────────────────────────────────────────
    token_version = Column(Integer, default=0, nullable=False)
    # Incrementing this invalidates ALL existing refresh tokens for user

    def is_locked(self) -> bool:
        """Check if the account is currently locked out."""
        if self.locked_until is None:
            return False
        return datetime.now(timezone.utc) < self.locked_until

    def __repr__(self) -> str:
        return f"<User {self.username} ({self.id})>"


class RefreshToken(Base, UUIDMixin, TimestampMixin):
    """
    Stored refresh tokens for token rotation.
    Each refresh token can only be used ONCE — if reused, all tokens
    for that user are revoked (detects token theft).
    """
    __tablename__ = "refresh_tokens"

    user_id = Column(String(36), nullable=False, index=True)
    token_hash = Column(String(255), nullable=False, unique=True)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    is_revoked = Column(Boolean, default=False, nullable=False)
    replaced_by = Column(String(36), nullable=True)  # Points to the new token
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)


class AuditLog(Base, UUIDMixin):
    """
    Immutable audit trail for security-relevant events.
    NEVER delete rows from this table.
    """
    __tablename__ = "audit_log"

    timestamp = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False,
        index=True,
    )
    user_id = Column(String(36), nullable=True, index=True)
    action = Column(String(100), nullable=False)  # e.g., "login", "logout", "password_change"
    ip_address = Column(String(45), nullable=True)
    user_agent = Column(String(500), nullable=True)
    details = Column(String(2000), nullable=True)  # JSON string with extra context
    severity = Column(String(20), default="info", nullable=False)  # info, warning, critical
