"""In-memory sliding-window rate limiting for form endpoints.

Deliberately dependency-free (no slowapi installed) and simple: per
(key, window) counters kept in a dict, pruned on each call. This is
per-PROCESS state — on serverless (Vercel) each instance has its own
counters, so it is abuse *protection*, not a hard global quota. The
limits are generous for real users and only bite on rapid repeats.

Usage as a FastAPI dependency (endpoints that already require login —
get_current_user is cached per request, so this costs no extra query):

    from app.rate_limit import rate_limit
    @router.post("/requests", dependencies=[Depends(rate_limit("blood_create", 5, 3600))])
"""
import time
from collections import defaultdict

from fastapi import Depends, HTTPException, Request

from app.auth import get_current_user
from app.models import User

# key -> list of request timestamps (seconds since epoch)
_BUCKETS: dict[str, list[float]] = defaultdict(list)


def _prune(key: str, window_seconds: int, now: float) -> list[float]:
    cutoff = now - window_seconds
    kept = [t for t in _BUCKETS[key] if t > cutoff]
    _BUCKETS[key] = kept
    return kept


def check_rate(key: str, limit: int, window_seconds: int) -> None:
    """Raise 429 when `key` already used `limit` calls in the window."""
    now = time.time()
    kept = _prune(key, window_seconds, now)
    if len(kept) >= limit:
        raise HTTPException(
            status_code=429,
            detail="Too many requests — please wait a while and try again.",
        )
    kept.append(now)
    _BUCKETS[key] = kept


def rate_limit(name: str, limit: int, window_seconds: int):
    """Dependency factory: limits per authenticated user."""

    async def _dependency(current_user: User = Depends(get_current_user)):
        check_rate(f"{name}:user:{current_user.id}", limit, window_seconds)

    return _dependency


def ip_rate_limit(name: str, limit: int, window_seconds: int):
    """Dependency factory: limits per client IP (for public endpoints)."""

    async def _dependency(request: Request):
        client = request.client.host if request.client else "unknown"
        check_rate(f"{name}:ip:{client}", limit, window_seconds)

    return _dependency


def reset_for_tests() -> None:
    """Clear all counters (tests only)."""
    _BUCKETS.clear()
