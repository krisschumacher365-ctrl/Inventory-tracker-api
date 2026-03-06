"""
Security Middleware
===================
Applies defense-in-depth security headers and request validation.
These mitigate entire classes of attacks (XSS, clickjacking, MIME sniffing, etc.)
"""

import time
import uuid
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.config import get_settings

settings = get_settings()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Adds hardened security headers to every response.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        response = await call_next(request)

        # ── Prevent XSS ─────────────────────────────────────────────
        # Content-Security-Policy: relaxed for docs UI, strict for API
        _docs_paths = ("/docs", "/redoc", "/openapi.json")
        if request.url.path in _docs_paths:
            # Swagger UI / ReDoc need CDN JS + CSS + inline scripts
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
                "img-src 'self' https://fastapi.tiangolo.com data:; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            )
        else:
            response.headers["Content-Security-Policy"] = (
                "default-src 'self'; "
                "script-src 'none'; "   # No scripts (this is an API server)
                "style-src 'none'; "
                "img-src 'none'; "
                "frame-ancestors 'none'; "
                "base-uri 'self'; "
                "form-action 'self'"
            )

        # ── Legacy XSS Protection (for older browsers) ────────────────
        response.headers["X-XSS-Protection"] = "1; mode=block"

        # ── Prevent Clickjacking ─────────────────────────────────────
        response.headers["X-Frame-Options"] = "DENY"

        # ── Prevent MIME type sniffing ───────────────────────────────
        response.headers["X-Content-Type-Options"] = "nosniff"

        # ── Referrer Policy ──────────────────────────────────────────
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"

        # ── HSTS (only over HTTPS) ───────────────────────────────────
        # max-age=31536000 = 1 year; includeSubDomains is critical
        response.headers["Strict-Transport-Security"] = (
            "max-age=31536000; includeSubDomains; preload"
        )

        # ── Permissions Policy ───────────────────────────────────────
        # Disable browser features the API doesn't need
        response.headers["Permissions-Policy"] = (
            "camera=(), microphone=(), geolocation=(), "
            "payment=(), usb=(), magnetometer=()"
        )

        # ── Misc ─────────────────────────────────────────────────────
        response.headers["X-DNS-Prefetch-Control"] = "off"
        response.headers["X-Permitted-Cross-Domain-Policies"] = "none"

        # ── Cache Control (prevent caching sensitive API responses) ───
        response.headers["Cache-Control"] = "no-store, no-cache, must-revalidate, private"
        response.headers["Pragma"] = "no-cache"

        # Remove server identification header
        if "server" in response.headers:
            del response.headers["server"]

        return response


class RequestIDMiddleware(BaseHTTPMiddleware):
    """
    Assigns a unique request ID to every request for tracing & debugging.
    The ID is returned in the response headers.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = str(uuid.uuid4())
        request.state.request_id = request_id

        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id

        return response


class RequestTimingMiddleware(BaseHTTPMiddleware):
    """
    Tracks request processing time. Useful for monitoring but also
    helps detect timing attacks (unusually slow responses).
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        start_time = time.perf_counter()
        response = await call_next(request)
        process_time = time.perf_counter() - start_time

        response.headers["X-Process-Time"] = f"{process_time:.4f}"
        return response


class TrustedHostMiddleware:
    """
    Reject requests with Host headers that don't match expected values.
    Prevents host header injection attacks.
    """

    def __init__(self, app, allowed_hosts: list[str] = None):
        self.app = app
        self.allowed_hosts = allowed_hosts or ["localhost", "127.0.0.1"]

    async def __call__(self, scope, receive, send):
        if scope["type"] in ("http", "websocket"):
            headers = dict(scope.get("headers", []))
            host = headers.get(b"host", b"").decode("utf-8").split(":")[0]

            if host and host not in self.allowed_hosts and "*" not in self.allowed_hosts:
                response = Response("Invalid host header", status_code=400)
                await response(scope, receive, send)
                return

        await self.app(scope, receive, send)
