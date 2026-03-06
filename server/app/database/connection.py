"""
Database Connection
===================
Async SQLAlchemy engine supporting both SQLite and PostgreSQL.
Backend is selected via application_variables/app_features.py.
"""

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy import event

from app.config import get_settings

settings = get_settings()


def _build_engine():
    """Create the async engine with appropriate settings per backend."""
    kwargs = {
        "echo": settings.DEBUG,
        "pool_pre_ping": True,
    }

    if settings.DATABASE_BACKEND == "sqlite":
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        # PostgreSQL pool settings
        kwargs["pool_size"] = 5
        kwargs["max_overflow"] = 10
        kwargs["pool_timeout"] = 30

    return create_async_engine(settings.DATABASE_URL, **kwargs)


engine = _build_engine()


# ── SQLite Hardening (only applies to SQLite connections) ─────────────
@event.listens_for(engine.sync_engine, "connect")
def set_sqlite_pragmas(dbapi_connection, connection_record):
    """
    Harden SQLite on every new connection:
    - WAL mode: better concurrency, crash recovery
    - foreign_keys: enforce referential integrity
    - journal_size_limit: cap WAL file growth
    - secure_delete: overwrite deleted data with zeros
    - temp_store: keep temp tables in memory
    """
    if settings.DATABASE_BACKEND != "sqlite":
        return

    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode=WAL")
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.execute("PRAGMA journal_size_limit=67108864")  # 64MB
    cursor.execute("PRAGMA secure_delete=ON")
    cursor.execute("PRAGMA temp_store=MEMORY")
    cursor.execute("PRAGMA busy_timeout=5000")
    cursor.close()


# Session factory
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncSession:
    """FastAPI dependency: yields a database session, auto-closes after request."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """
    Create all tables. Called on server startup.
    When Alembic migrations are enabled, this is skipped
    in favor of `alembic upgrade head`.
    """
    from application_variables.app_features import ENABLE_MIGRATIONS
    if ENABLE_MIGRATIONS:
        return  # Alembic handles schema management

    # Import custom models so they get registered
    try:
        import application_variables.app_models  # noqa: F401
    except ImportError:
        pass

    from app.models.base import Base
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def close_db():
    """Dispose engine on shutdown."""
    await engine.dispose()
