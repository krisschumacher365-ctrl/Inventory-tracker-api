"""
Rate Limiter
=============
Supports both in-memory and Redis-backed rate limiting.
Backend is selected via application_variables/app_features.py.
"""

import time
from collections import defaultdict
from typing import Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.config import get_settings

settings = get_settings()


class SlidingWindowRateLimiter:
    """
    In-memory sliding window counter rate limiter.
    Tracks requests per client IP within a rolling time window.
    """

    def __init__(self, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: dict[str, list[float]] = defaultdict(list)

    def is_allowed(self, client_id: str) -> tuple[bool, dict]:
        now = time.time()
        window_start = now - self.window_seconds

        self._requests[client_id] = [
            ts for ts in self._requests[client_id] if ts > window_start
        ]

        current_count = len(self._requests[client_id])
        remaining = max(0, self.max_requests - current_count)

        headers = {
            "X-RateLimit-Limit": str(self.max_requests),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(int(window_start + self.window_seconds)),
        }

        if current_count >= self.max_requests:
            oldest = self._requests[client_id][0] if self._requests[client_id] else now
            retry_after = int(oldest + self.window_seconds - now) + 1
            headers["Retry-After"] = str(retry_after)
            return False, headers

        self._requests[client_id].append(now)
        return True, headers

    def cleanup(self):
        """Remove stale entries to prevent memory leaks."""
        now = time.time()
        window_start = now - self.window_seconds
        stale_keys = [
            key for key, timestamps in self._requests.items()
            if not timestamps or timestamps[-1] < window_start
        ]
        for key in stale_keys:
            del self._requests[key]


class RedisRateLimiter:
    """
    Redis-backed sliding window rate limiter.
    Works across multiple workers and persists through restarts.
    Requires: pip install redis
    """

    def __init__(self, redis_url: str, max_requests: int = 60, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._redis = None
        self._redis_url = redis_url

    def _get_redis(self):
        if self._redis is None:
            try:
                import redis
                self._redis = redis.from_url(self._redis_url, decode_responses=True)
            except ImportError:
                raise RuntimeError(
                    "Redis rate limiting requires the 'redis' package. "
                    "Install it: pip install redis"
                )
        return self._redis

    def is_allowed(self, client_id: str) -> tuple[bool, dict]:
        r = self._get_redis()
        now = time.time()
        window_start = now - self.window_seconds
        key = f"ratelimit:{client_id}"

        pipe = r.pipeline()
        pipe.zremrangebyscore(key, 0, window_start)
        pipe.zcard(key)
        pipe.zadd(key, {str(now): now})
        pipe.expire(key, self.window_seconds + 1)
        results = pipe.execute()

        current_count = results[1]
        remaining = max(0, self.max_requests - current_count)

        headers = {
            "X-RateLimit-Limit": str(self.max_requests),
            "X-RateLimit-Remaining": str(remaining),
            "X-RateLimit-Reset": str(int(now + self.window_seconds)),
        }

        if current_count >= self.max_requests:
            headers["Retry-After"] = str(self.window_seconds)
            return False, headers

        return True, headers


def _create_limiter(max_requests: int, window_seconds: int = 60):
    """Factory: create the right limiter based on config."""
    if settings.RATE_LIMIT_BACKEND == "redis":
        return RedisRateLimiter(settings.REDIS_URL, max_requests, window_seconds)
    return SlidingWindowRateLimiter(max_requests, window_seconds)


# Module-level rate limiter instances
_global_limiter = _create_limiter(max_requests=settings.RATE_LIMIT_PER_MINUTE)
_auth_limiter = _create_limiter(max_requests=10)  # Stricter for auth


class RateLimitMiddleware(BaseHTTPMiddleware):
    """
    Applies rate limiting based on client IP.
    Auth endpoints get stricter limits.
    """

    async def dispatch(self, request: Request, call_next: Callable):
        client_ip = self._get_client_ip(request)

        path = request.url.path
        if "/auth/" in path:
            limiter = _auth_limiter
        else:
            limiter = _global_limiter

        allowed, headers = limiter.is_allowed(client_ip)

        if not allowed:
            response = JSONResponse(
                status_code=429,
                content={
                    "detail": "Too many requests. Please slow down.",
                    "retry_after": headers.get("Retry-After", "60"),
                },
            )
            for key, value in headers.items():
                response.headers[key] = value
            return response

        response = await call_next(request)
        for key, value in headers.items():
            response.headers[key] = value
        return response

    @staticmethod
    def _get_client_ip(request: Request) -> str:
        if request.client:
            return request.client.host
        return "unknown"
