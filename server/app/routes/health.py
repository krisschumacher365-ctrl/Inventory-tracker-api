"""
Health Check Routes
===================
Endpoints for monitoring server health and readiness.
These should NOT require authentication.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.database.connection import get_db

settings = get_settings()

router = APIRouter(tags=["Health"])


@router.get("/health")
async def health_check():
    """Basic liveness check — returns 200 if the server is running."""
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": settings.APP_VERSION,
    }


@router.get("/health/ready")
async def readiness_check(db: AsyncSession = Depends(get_db)):
    """
    Readiness check — verifies the server can handle requests.
    Checks database connectivity.
    """
    checks = {}

    # Database check
    try:
        result = await db.execute(text("SELECT 1"))
        result.scalar()
        checks["database"] = "connected"
    except Exception as e:
        checks["database"] = f"error: {str(e)}"

    all_ok = all(v == "connected" for v in checks.values())

    return {
        "status": "ready" if all_ok else "degraded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "checks": checks,
    }
