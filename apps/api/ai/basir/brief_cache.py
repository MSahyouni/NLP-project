"""
Brief caching (Redis if available, otherwise in-memory).

Keyed by a stable hash of (query + filters). TTL default: 30 minutes.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass
from typing import Any, Optional

from configs.settings import settings


def make_cache_key(prefix: str, payload: dict) -> str:
    raw = json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    h = hashlib.sha256(raw.encode("utf-8")).hexdigest()
    return f"{prefix}:{h}"


@dataclass
class _MemEntry:
    value: Any
    expires_at: float


_mem: dict[str, _MemEntry] = {}


def _mem_get(key: str) -> Optional[Any]:
    e = _mem.get(key)
    if not e:
        return None
    if time.time() >= e.expires_at:
        _mem.pop(key, None)
        return None
    return e.value


def _mem_set(key: str, value: Any, ttl_seconds: int) -> None:
    _mem[key] = _MemEntry(value=value, expires_at=time.time() + ttl_seconds)


def _get_redis_client():
    try:
        import redis  # type: ignore

        url = getattr(settings, "REDIS_URL", None)
        if not url:
            return None
        return redis.from_url(url, decode_responses=True)
    except Exception:
        return None


def get_cached_json(key: str) -> Optional[dict]:
    r = _get_redis_client()
    if r is not None:
        try:
            raw = r.get(key)
            if not raw:
                return None
            return json.loads(raw)
        except Exception:
            # fallback to memory
            pass
    v = _mem_get(key)
    return v if isinstance(v, dict) else None


def set_cached_json(key: str, value: dict, ttl_seconds: int = 1800) -> None:
    r = _get_redis_client()
    if r is not None:
        try:
            r.setex(key, ttl_seconds, json.dumps(value, ensure_ascii=False))
            return
        except Exception:
            # fallback to memory
            pass
    _mem_set(key, value, ttl_seconds)

