"""Small TTL cache for safe, read-only library lookups (own improvement)."""
from __future__ import annotations
import time
from threading import RLock

_CACHE = {}
_LOCK = RLock()
DEFAULT_TTL_SECONDS = 30

def get(key, now=None):
    now = time.monotonic() if now is None else now
    with _LOCK:
        item = _CACHE.get(key)
        if not item:
            return None
        expires, value = item
        if now >= expires:
            _CACHE.pop(key, None)
            return None
        # Return a copy so callers cannot mutate cached values.
        import copy
        return copy.deepcopy(value)

def set_value(key, value, ttl=DEFAULT_TTL_SECONDS, now=None):
    now = time.monotonic() if now is None else now
    import copy
    with _LOCK:
        _CACHE[key] = (now + ttl, copy.deepcopy(value))

def invalidate(prefix=None):
    with _LOCK:
        if prefix is None:
            _CACHE.clear()
        else:
            for key in list(_CACHE):
                if key.startswith(prefix):
                    _CACHE.pop(key, None)

def stats():
    with _LOCK:
        return {'entries': len(_CACHE)}
