import uuid
from django.core.cache import cache

def _version_key(tenant_id: uuid.UUID | str) -> str:
    return f"pub_cache_version:{tenant_id}"

def get_publication_cache_version(tenant_id: uuid.UUID | str) -> int:
    key = _version_key(tenant_id)
    version = cache.get(key)
    if version is None:
        if cache.add(key, 1, timeout=None):
            return 1
        return int(cache.get(key, 1))
    return int(version)

def bump_publication_cache_version(tenant_id: uuid.UUID | str) -> int:
    key = _version_key(tenant_id)
    try:
        return cache.incr(key)
    except ValueError:
        if cache.add(key, 2, timeout=None):
            return 2
        return cache.incr(key)
