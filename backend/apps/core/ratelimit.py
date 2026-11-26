from django.core.cache import cache


def hit(key, limit, window_seconds=60):
    """Count one request in the current window. Returns True while the caller is within the limit."""
    cache.add(key, 0, timeout=window_seconds)
    try:
        count = cache.incr(key)
    except ValueError:  # the key expired between add and incr
        cache.set(key, 1, timeout=window_seconds)
        count = 1
    return count <= limit
