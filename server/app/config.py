"""
Server Configuration
====================
All security-sensitive values are loaded from environment variables.
Application identity is loaded from application_variables/app_identity.py.
NEVER hardcode secrets in source code.
"""

import os
import secrets
from pathlib import Path
from functools import lru_cache

from pydantic_settings import BaseSettings
from pydantic import field_validator

# Import app identity from the customizable variables
import sys
_server_dir = str(Path(__file__).resolve().parent.parent)
if _server_dir not in sys.path:
    sys.path.insert(0, _server_dir)

from application_variables.app_identity import (
    APP_NAME, APP_VERSION, DB_NAME, LOG_FILENAME, API_PREFIX,
    ALLOWED_HOSTS,
)
from application_variables.app_features import (
    DATABASE_BACKEND, POSTGRES_HOST, POSTGRES_PORT, POSTGRES_USER, POSTGRES_DB,
    RATE_LIMIT_BACKEND, REDIS_URL,
)

# Resolve .env relative to the server directory (not CWD)
_ENV_FILE = str(Path(_server_dir) / ".env")


class Settings(BaseSettings):
    """
    Application settings loaded from .env file and environment variables.
    Environment variables take precedence over .env file values.
    """

    # ── Application (defaults from app_identity.py) ──────────────────
    APP_NAME: str = APP_NAME
    APP_VERSION: str = APP_VERSION
    DEBUG: bool = False
    ENVIRONMENT: str = "production"  # production | development | testing

    # ── Server ───────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8443
    WORKERS: int = 1

    # ── Paths ────────────────────────────────────────────────────────
    BASE_DIR: str = _server_dir
    DATA_DIR: str = ""
    CERTS_DIR: str = ""

    # ── Security ─────────────────────────────────────────────────────
    SECRET_KEY: str = ""  # MUST be set in .env
    ENCRYPTION_KEY: str = ""  # Fernet key for data-at-rest encryption

    # ── JWT ───────────────────────────────────────────────────────────
    JWT_SECRET_KEY: str = ""  # Separate key for JWT signing
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15  # Short-lived access tokens
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── OAuth2 ────────────────────────────────────────────────────────
    OAUTH2_TOKEN_URL: str = f"{API_PREFIX}/auth/token"

    # ── Database ──────────────────────────────────────────────────────
    DATABASE_BACKEND: str = DATABASE_BACKEND
    DATABASE_URL: str = ""  # Auto-constructed if empty

    # ── Rate Limiting ─────────────────────────────────────────────────
    RATE_LIMIT_PER_MINUTE: int = 60
    RATE_LIMIT_BURST: int = 10
    RATE_LIMIT_BACKEND: str = RATE_LIMIT_BACKEND
    REDIS_URL: str = REDIS_URL

    # ── CORS ──────────────────────────────────────────────────────────
    CORS_ORIGINS: list[str] = []  # Empty = no CORS allowed (strict)
    CORS_ALLOW_CREDENTIALS: bool = False
    CORS_ALLOW_METHODS: list[str] = ["GET", "POST"]
    CORS_ALLOW_HEADERS: list[str] = ["Authorization", "Content-Type"]

    # ── TLS ───────────────────────────────────────────────────────────
    TLS_CERT_FILE: str = ""
    TLS_KEY_FILE: str = ""

    # ── Logging ───────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = ""

    # ── Password Policy ───────────────────────────────────────────────
    PASSWORD_MIN_LENGTH: int = 12
    PASSWORD_REQUIRE_UPPERCASE: bool = True
    PASSWORD_REQUIRE_LOWERCASE: bool = True
    PASSWORD_REQUIRE_DIGIT: bool = True
    PASSWORD_REQUIRE_SPECIAL: bool = True
    BCRYPT_ROUNDS: int = 12

    # ── Session / Token Security ──────────────────────────────────────
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 30

    # ── Trusted Hosts ─────────────────────────────────────────────────
    ALLOWED_HOSTS: list[str] = ALLOWED_HOSTS

    @field_validator("SECRET_KEY", mode="before")
    @classmethod
    def generate_secret_if_empty(cls, v: str) -> str:
        if not v:
            print("⚠  WARNING: SECRET_KEY not set. Generating temporary key. Set it in .env for production!")
            return secrets.token_urlsafe(64)
        return v

    @field_validator("JWT_SECRET_KEY", mode="before")
    @classmethod
    def generate_jwt_secret_if_empty(cls, v: str) -> str:
        if not v:
            print("⚠  WARNING: JWT_SECRET_KEY not set. Generating temporary key. Set it in .env for production!")
            return secrets.token_urlsafe(64)
        return v

    def model_post_init(self, __context) -> None:
        """Set computed defaults after model initialization."""
        if not self.DATA_DIR:
            self.DATA_DIR = str(Path(self.BASE_DIR) / "data")
        if not self.CERTS_DIR:
            self.CERTS_DIR = str(Path(self.BASE_DIR) / "certs")

        # Auto-construct DATABASE_URL based on backend
        if not self.DATABASE_URL:
            if self.DATABASE_BACKEND == "postgresql":
                pg_db = POSTGRES_DB or DB_NAME
                self.DATABASE_URL = (
                    f"postgresql+asyncpg://{POSTGRES_USER}"
                    f"@{POSTGRES_HOST}:{POSTGRES_PORT}/{pg_db}"
                )
            else:
                db_path = Path(self.DATA_DIR) / "db" / f"{DB_NAME}.db"
                self.DATABASE_URL = f"sqlite+aiosqlite:///{db_path}"

        if not self.TLS_CERT_FILE:
            self.TLS_CERT_FILE = str(Path(self.CERTS_DIR) / "server.crt")
        if not self.TLS_KEY_FILE:
            self.TLS_KEY_FILE = str(Path(self.CERTS_DIR) / "server.key")
        if not self.LOG_FILE:
            self.LOG_FILE = str(Path(self.DATA_DIR) / "logs" / f"{LOG_FILENAME}.log")

    class Config:
        env_file = _ENV_FILE
        env_file_encoding = "utf-8"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """Cached settings singleton. Call this throughout the app."""
    return Settings()
