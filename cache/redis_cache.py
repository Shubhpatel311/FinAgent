"""
redis_cache.py — Redis Caching Layer

Provides a RedisCache class with a cache_tool(key_prefix, ttl) decorator
for caching tool results. Graceful no-op on Redis errors — never crashes the app.
"""

from __future__ import annotations

import json
import hashlib
import logging
import os
from functools import wraps
from typing import Any, Callable

logger = logging.getLogger(__name__)

# ── Redis Connection (lazy, graceful) ────────────────────────────────────────

_redis_client = None
_redis_available = False


def _get_redis():
    """Lazily initialize Redis connection. Returns None if unavailable."""
    global _redis_client, _redis_available

    if _redis_client is not None:
        return _redis_client if _redis_available else None

    redis_url = os.getenv("REDIS_URL")
    if not redis_url:
        logger.info("REDIS_URL not set — caching disabled (no-op mode)")
        _redis_available = False
        _redis_client = "disabled"
        return None

    try:
        import redis
        _redis_client = redis.from_url(redis_url, decode_responses=True)
        _redis_client.ping()
        _redis_available = True
        logger.info("Redis connected at %s", redis_url)
        return _redis_client
    except Exception as e:
        logger.warning("Redis not available (%s) — caching disabled", e)
        _redis_available = False
        _redis_client = "disabled"
        return None


class RedisCache:
    """
    Simple Redis cache wrapper.

    All operations are no-ops if Redis is unavailable.
    """

    @staticmethod
    def get(key: str) -> Any | None:
        r = _get_redis()
        if r is None:
            return None
        try:
            data = r.get(key)
            return json.loads(data) if data else None
        except Exception as e:
            logger.debug("Redis GET error: %s", e)
            return None

    @staticmethod
    def set(key: str, value: Any, ttl: int = 300) -> bool:
        r = _get_redis()
        if r is None:
            return False
        try:
            r.setex(key, ttl, json.dumps(value, default=str))
            return True
        except Exception as e:
            logger.debug("Redis SET error: %s", e)
            return False

    @staticmethod
    def delete(key: str) -> bool:
        r = _get_redis()
        if r is None:
            return False
        try:
            r.delete(key)
            return True
        except Exception as e:
            logger.debug("Redis DELETE error: %s", e)
            return False


def cache_tool(key_prefix: str, ttl: int = 300) -> Callable:
    """
    Decorator that caches the return value of a function in Redis.

    Usage:
        @cache_tool("market", ttl=300)
        def _fetch_market_data_impl(ticker, period):
            ...

    The cache key is: {key_prefix}:{md5(args+kwargs)}

    Graceful degradation:
    - If Redis is unavailable, the function runs normally without caching.
    - If Redis raises an error, the function runs normally.
    """

    def decorator(func: Callable) -> Callable:
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Build a cache key from args
            key_data = f"{key_prefix}:{args}:{sorted(kwargs.items())}"
            cache_key = f"{key_prefix}:{hashlib.md5(key_data.encode()).hexdigest()}"

            # Try cache first
            cached = RedisCache.get(cache_key)
            if cached is not None:
                logger.debug("Cache HIT for %s", cache_key)
                return cached

            # Execute the function
            result = func(*args, **kwargs)

            # Store in cache (if result is cacheable)
            if result is not None and not (isinstance(result, dict) and result.get("error")):
                RedisCache.set(cache_key, result, ttl)
                logger.debug("Cache SET for %s (ttl=%ds)", cache_key, ttl)

            return result

        return wrapper

    return decorator
