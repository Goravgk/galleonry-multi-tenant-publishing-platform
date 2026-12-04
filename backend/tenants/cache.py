import hashlib
import json
import uuid
from typing import Any

from django.core.cache import cache
from django.db import transaction


VERSION_KEY_PREFIX = "pub_cache_version:"
DEFAULT_VERSION = 1
VERSION_TIMEOUT = None
PUBLIC_FEATURED_CACHE_KEY = "public:featured_publications:v4"


def invalidate_featured_publications() -> None:
    """Clear the cached featured publications list."""
    cache.delete(PUBLIC_FEATURED_CACHE_KEY)


def _normalize_tenant_id(tenant_id: uuid.UUID | str) -> str:
    """Validate and normalize tenant UUID."""
    try:
        return str(uuid.UUID(str(tenant_id)))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid tenant UUID.") from exc


def _version_key(tenant_id: uuid.UUID | str) -> str:
    return f"{VERSION_KEY_PREFIX}{_normalize_tenant_id(tenant_id)}"


def _publication_slug_version_key(slug: str) -> str:
    if not isinstance(slug, str) or not slug.strip():
        raise ValueError("Invalid publication slug.")

    return f"pub:{slug.strip().lower()}:version"


def get_publication_slug_cache_version(slug: str) -> int:
    """Get or initialize the public cache version keyed by publication slug."""

    key = _publication_slug_version_key(slug)
    version = cache.get(key)

    if version is None:
        if cache.add(key, DEFAULT_VERSION, timeout=VERSION_TIMEOUT):
            return DEFAULT_VERSION

        version = cache.get(key, DEFAULT_VERSION)

    try:
        version = int(version)
        if version < DEFAULT_VERSION:
            raise ValueError("Cache version must be positive.")
        return version
    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            "Publication cache version is corrupted."
        ) from exc


def bump_publication_slug_cache_version(slug: str) -> int:
    """Increment a publication's public cache version by slug."""

    key = _publication_slug_version_key(slug)
    invalidate_featured_publications()

    try:
        return cache.incr(key)
    except ValueError:
        if cache.add(key, DEFAULT_VERSION + 1, timeout=VERSION_TIMEOUT):
            return DEFAULT_VERSION + 1
        return cache.incr(key)


def bump_publication_slug_cache_on_commit(
    slug: str,
    *,
    using: str | None = None,
) -> None:
    """Invalidate slug-keyed public caches after a successful transaction."""

    key = _publication_slug_version_key(slug)
    normalized_slug = key[len("pub:") : -len(":version")]

    transaction.on_commit(
        lambda: bump_publication_slug_cache_version(normalized_slug),
        using=using,
    )


def get_publication_cache_version(tenant_id: uuid.UUID | str) -> int:
    """Get or initialize the publication cache version."""

    key = _version_key(tenant_id)

    version = cache.get(key)

    if version is None:
        if cache.add(key, DEFAULT_VERSION, timeout=VERSION_TIMEOUT):
            return DEFAULT_VERSION

        version = cache.get(key, DEFAULT_VERSION)

    try:
        version = int(version)

        if version < DEFAULT_VERSION:
            raise ValueError("Cache version must be positive.")

        return version

    except (TypeError, ValueError) as exc:
        raise RuntimeError(
            "Publication cache version is corrupted."
        ) from exc


def bump_publication_cache_version(tenant_id: uuid.UUID | str) -> int:
    """Increment publication cache version to invalidate old cache keys."""

    key = _version_key(tenant_id)
    invalidate_featured_publications()

    try:
        return cache.incr(key)

    except ValueError:
        if cache.add(key, DEFAULT_VERSION + 1, timeout=VERSION_TIMEOUT):
            return DEFAULT_VERSION + 1

        return cache.incr(key)


def bump_publication_cache_on_commit(
    tenant_id: uuid.UUID | str,
    *,
    using: str | None = None,
) -> None:
    """
    Invalidate publication cache only after successful DB transaction commit.
    """

    tid = _normalize_tenant_id(tenant_id)

    transaction.on_commit(
        lambda: bump_publication_cache_version(tid),
        using=using,
    )


def build_publication_cache_key(
    tenant_id: uuid.UUID | str,
    identifier: str,
    params: dict[str, Any] | None = None,
) -> str:
    """
    Build deterministic, tenant-isolated, versioned cache key.

    Format:
        pub:<uuid>:v<version>:<identifier>[:<sha256_16>]
    """

    if not isinstance(identifier, str) or not identifier.strip():
        raise ValueError("Cache identifier must be a non-empty string.")

    tid = _normalize_tenant_id(tenant_id)

    version = get_publication_cache_version(tid)

    key = f"pub:{tid}:v{version}:{identifier}"

    if params:
        normalized = json.dumps(
            params,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

        digest = hashlib.sha256(
            normalized.encode("utf-8")
        ).hexdigest()[:16]

        key = f"{key}:{digest}"

    return key
