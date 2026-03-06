"""
App Features
=============
Toggle framework features on/off per project.
This controls which optional subsystems are loaded at startup.

┌─────────────────────────────────────────────────────────┐
│  TOGGLE FEATURES FOR EACH PROJECT                       │
└─────────────────────────────────────────────────────────┘
"""

# ── Database Backend ──────────────────────────────────────────────────
# Options: "sqlite" | "postgresql"
# SQLite: zero config, great for dev and small apps
# PostgreSQL: for production multi-user apps
DATABASE_BACKEND = "sqlite"

# PostgreSQL connection (only used if DATABASE_BACKEND = "postgresql")
# Override via environment variable DATABASE_URL in .env
POSTGRES_HOST = "localhost"
POSTGRES_PORT = 5432
POSTGRES_USER = "app_user"
POSTGRES_PASSWORD = ""  # Always set this in .env, never here
POSTGRES_DB = ""  # Auto-filled from app_identity.DB_NAME if empty

# ── Rate Limiting Backend ────────────────────────────────────────────
# Options: "memory" | "redis"
# Memory: simple, single-worker only, resets on restart
# Redis: persistent, works with multiple workers
RATE_LIMIT_BACKEND = "memory"

# Redis connection (only used if RATE_LIMIT_BACKEND = "redis")
REDIS_URL = "redis://localhost:6379/0"

# ── Background Tasks ─────────────────────────────────────────────────
# Enable the background task system (for emails, notifications, etc.)
ENABLE_BACKGROUND_TASKS = False

# Options: "asyncio" | "redis"
# asyncio: simple in-process task queue (good for dev)
# redis: persistent job queue via ARQ (good for production)
BACKGROUND_TASK_BACKEND = "asyncio"

# ── Optional Features ────────────────────────────────────────────────
ENABLE_FILE_UPLOADS = True
ENABLE_EMAIL_VERIFICATION = False
ENABLE_PASSWORD_RESET = False
ENABLE_WEBSOCKETS = False

# ── Database Migrations ──────────────────────────────────────────────
# Enable Alembic migrations (recommended for production)
# When False, uses create_all() for quick prototyping
ENABLE_MIGRATIONS = False
