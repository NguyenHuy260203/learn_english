"""Fixed-window rate limiter for auth endpoints.

NOTE: counters are in-process, so limits are per-worker (acceptable for v1, no Redis).
"""
import time

from fastapi import HTTPException, Request, status

from app.config import settings

_NO_HOST = "unknown"
_counters: dict[tuple[str, str], tuple[float, int]] = {}  # key -> (window_start, count)


def _now() -> float:
    return time.monotonic()


def reset() -> None:
    """Clear all limiter state (test hook)."""
    _counters.clear()


def check(host: str | None, route: str) -> None:
    """Count one attempt for (host, route); raise 429 when over the limit.

    Max/window are read from settings at call time so tests can override them.
    """
    key = (host or _NO_HOST, route)
    now = _now()
    window = settings.AUTH_RATELIMIT_WINDOW_SEC
    start, count = _counters.get(key, (now, 0))
    if now - start >= window:
        start, count = now, 0
    count += 1
    _counters[key] = (start, count)
    if count > settings.AUTH_RATELIMIT_MAX:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "Too many requests")


async def auth_rate_limit(request: Request) -> None:
    """Dependency: runs before the handler body, counts every attempt."""
    route = request.scope.get("route")
    name = getattr(route, "name", None) or request.url.path
    check(request.client.host if request.client else None, name)
