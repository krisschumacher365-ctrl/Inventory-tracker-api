"""
Main Application
=================
FastAPI application with comprehensive security hardening.
All customization flows through application_variables/.

Security layers:
1. TLS/HTTPS (encrypted transport)
2. Trusted Host validation (host header injection prevention)
3. Security headers (XSS, clickjacking, MIME sniffing)
4. Rate limiting (brute-force / DoS protection)
5. CORS lockdown (origin restriction)
6. Input validation (injection prevention)
7. OAuth2 + JWT (authentication)
8. RBAC (authorization)
9. Encrypted data-at-rest (Fernet AES)
10. Audit logging with PII redaction
"""

import importlib
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.database.connection import init_db, close_db
from app.routes.auth_routes import router as auth_router
from app.routes.health import router as health_router
from app.security.middleware import (
    SecurityHeadersMiddleware,
    RequestIDMiddleware,
    RequestTimingMiddleware,
    TrustedHostMiddleware,
)
from app.security.rate_limiter import RateLimitMiddleware
from app.utils.logging import setup_logging, get_logger

from application_variables.app_identity import API_PREFIX, ALLOWED_HOSTS
from application_variables.app_features import ENABLE_BACKGROUND_TASKS

settings = get_settings()
logger = get_logger("main")


# ── Application Lifespan ──────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    # ── Startup ──────────────────────────────────────────────────────
    setup_logging()
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info(f"Environment: {settings.ENVIRONMENT}")
    logger.info(f"Debug mode: {settings.DEBUG}")
    logger.info(f"Database backend: {settings.DATABASE_BACKEND}")

    await init_db()
    logger.info("Database initialized")

    # Initialize background tasks if enabled
    if ENABLE_BACKGROUND_TASKS:
        from app.utils.tasks import init_background_tasks
        init_background_tasks()
        logger.info("Background task system initialized")

    yield

    # ── Shutdown ─────────────────────────────────────────────────────
    logger.info("Shutting down...")
    await close_db()
    logger.info("Database connections closed")


# ── Create Application ────────────────────────────────────────────────

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    lifespan=lifespan,
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
    openapi_url="/openapi.json" if settings.DEBUG else None,
)


# ── Middleware Stack (applied bottom-to-top) ──────────────────────────

# 1. Request ID tracking
app.add_middleware(RequestIDMiddleware)

# 2. Request timing
app.add_middleware(RequestTimingMiddleware)

# 3. Rate limiting
app.add_middleware(RateLimitMiddleware)

# 4. Security headers
app.add_middleware(SecurityHeadersMiddleware)

# 5. CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=settings.CORS_ALLOW_CREDENTIALS,
    allow_methods=settings.CORS_ALLOW_METHODS,
    allow_headers=settings.CORS_ALLOW_HEADERS,
    expose_headers=["X-Request-ID", "X-Process-Time"],
)

# 6. Trusted Host validation (prevents host header injection)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=ALLOWED_HOSTS)


# ── Global Exception Handler ─────────────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Catch-all — NEVER leak internal error details to the client."""
    request_id = getattr(request.state, "request_id", "unknown")
    logger.error(f"Unhandled exception [req:{request_id}]: {exc}", exc_info=True)

    return JSONResponse(
        status_code=500,
        content={
            "detail": "An internal error occurred",
            "request_id": request_id,
        },
    )


# ── Core Routes ───────────────────────────────────────────────────────

app.include_router(health_router)
app.include_router(auth_router)


# ── Custom Routes (from application_variables/app_routes.py) ──────────

def _load_custom_routes():
    """Dynamically load route modules registered in app_routes.py."""
    try:
        from application_variables.app_routes import CUSTOM_ROUTES
    except ImportError:
        return

    for route_config in CUSTOM_ROUTES:
        module_path = route_config["module"]
        attr_name = route_config.get("attr", "router")

        try:
            module = importlib.import_module(module_path)
            router = getattr(module, attr_name)
            app.include_router(router)
            logger.info(f"Loaded custom route: {module_path}")
        except (ImportError, AttributeError) as e:
            logger.error(f"Failed to load route {module_path}: {e}")


_load_custom_routes()


# ── Root ──────────────────────────────────────────────────────────────

@app.get("/")
async def root():
    return {
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running",
    }
