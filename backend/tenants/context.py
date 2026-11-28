
"""
Tenant context management for PostgreSQL Row-Level Security.

Responsibilities:
- Maintain tenant context in Python using ContextVar.
- Bind tenant context in PostgreSQL using transaction-local set_config().
- Support nested tenant contexts.
- Restore previous tenant context safely.
- Resolve active public publications by slug.
- Provide DRF integration for public tenant endpoints.

Security:
- PostgreSQL RLS is the actual tenant isolation boundary.
- Runtime database role must not have BYPASSRLS or superuser privileges.
- Tenant activation must happen inside transaction.atomic().
- Public tenant endpoints must execute inside a request-wide transaction.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import TYPE_CHECKING, Iterator
from uuid import UUID

from django.db import connection, transaction
from django.http import Http404
from django.shortcuts import get_object_or_404

if TYPE_CHECKING:
    from tenants.models import Publication



_current_tenant_id: ContextVar[UUID | None] = ContextVar(
    "current_tenant_id",
    default=None,
)


@dataclass(frozen=True)
class TenantActivation:
    """
    Represents an active tenant context.

    context_token:
        Token required to restore the previous Python ContextVar value.

    previous_db_tenant_id:
        Previous PostgreSQL transaction-local tenant setting.
    """

    context_token: Token[UUID | None]
    previous_db_tenant_id: str | None



def _normalize_tenant_id(
    tenant_id: UUID | str | None,
) -> UUID | None:
    """Normalize tenant IDs into UUID objects."""

    if tenant_id is None:
        return None

    if isinstance(tenant_id, UUID):
        return tenant_id

    try:
        return UUID(str(tenant_id))
    except (ValueError, TypeError, AttributeError) as exc:
        raise ValueError("Invalid tenant UUID.") from exc



def get_current_tenant_id() -> UUID | None:
    """Return the tenant ID associated with the current Python context."""

    return _current_tenant_id.get()


def set_current_tenant_id(
    tenant_id: UUID | str | None,
) -> Token[UUID | None]:
    """
    Set the Python tenant context.

    Returns a ContextVar token that can restore the previous value.

    This function does not modify PostgreSQL RLS settings.
    """

    normalized_id = _normalize_tenant_id(tenant_id)

    return _current_tenant_id.set(normalized_id)


def reset_current_tenant_id(
    token: Token[UUID | None],
) -> None:
    """Restore the previous Python tenant context."""

    _current_tenant_id.reset(token)


def clear_current_tenant_id() -> None:
    """
    Clear only the Python tenant context.

    This does not modify PostgreSQL RLS settings.
    """

    _current_tenant_id.set(None)



def _get_database_tenant_id() -> str | None:
    """Return the current PostgreSQL tenant setting."""

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT current_setting(
                'app.current_tenant_id',
                true
            )
            """
        )

        return cursor.fetchone()[0]


def _set_database_tenant_id(
    tenant_id: UUID | str | None,
) -> None:
    """
    Set PostgreSQL's transaction-local tenant context.

    Passing None clears the current transaction-local setting.
    """

    if not connection.in_atomic_block:
        raise RuntimeError(
            "PostgreSQL tenant context requires an active transaction."
        )

    value = str(tenant_id) if tenant_id is not None else ""

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT set_config(
                'app.current_tenant_id',
                %s,
                true
            )
            """,
            [value],
        )



def activate_tenant(
    tenant_id: UUID | str,
) -> TenantActivation:
    """
    Activate tenant isolation in Python and PostgreSQL.

    Must execute inside transaction.atomic().

    Saves the previous Python and PostgreSQL contexts so nested
    tenant activation can be restored correctly.
    """

    if not connection.in_atomic_block:
        raise RuntimeError(
            "activate_tenant() must run inside transaction.atomic()."
        )

    normalized_id = _normalize_tenant_id(tenant_id)

    if normalized_id is None:
        raise ValueError("Tenant ID cannot be None.")

    previous_db_id = _get_database_tenant_id()

    context_token = _current_tenant_id.set(normalized_id)

    try:
        _set_database_tenant_id(normalized_id)

    except Exception:
        _current_tenant_id.reset(context_token)
        raise

    return TenantActivation(
        context_token=context_token,
        previous_db_tenant_id=previous_db_id,
    )


def deactivate_tenant(
    activation: TenantActivation,
) -> None:
    """
    Restore previous Python and PostgreSQL tenant contexts.

    Python context is always restored.

    PostgreSQL context is restored only when the current transaction
    is healthy. When rollback is pending, PostgreSQL handles the
    transaction-local setting through rollback/savepoint semantics.
    """

    try:
        if (
            connection.in_atomic_block
            and not connection.needs_rollback
        ):
            _set_database_tenant_id(
                activation.previous_db_tenant_id
            )

    finally:
        _current_tenant_id.reset(
            activation.context_token
        )


@contextmanager
def tenant_context(
    tenant_id: UUID | str,
) -> Iterator[None]:
    """
    Execute operations inside an isolated tenant transaction.

    Supports nested tenant contexts.

    Example:

        with tenant_context(publication.id):
            posts = Post.objects.all()
    """

    with transaction.atomic():
        activation = activate_tenant(tenant_id)

        try:
            yield

        finally:
            deactivate_tenant(activation)



def resolve_public_publication(
    slug: str,
) -> tuple[Publication, TenantActivation]:
    """
    Resolve an active Publication by public slug and activate its
    tenant context in both Python and PostgreSQL.

    Must be called inside an active transaction.

    Publication must not have restrictive tenant RLS that prevents
    public slug resolution before tenant activation.

    The caller is responsible for deactivating the returned activation.
    """

    if not connection.in_atomic_block:
        raise RuntimeError(
            "resolve_public_publication() requires an active transaction."
        )

    normalized_slug = (slug or "").strip().lower()

    if not normalized_slug:
        raise Http404("Publication not found.")

    from tenants.models import Publication

    publication = get_object_or_404(
        Publication,
        slug=normalized_slug,
        is_active=True,
    )

    activation = activate_tenant(publication.id)

    return publication, activation



@contextmanager
def public_tenant_context(
    slug: str,
) -> Iterator[Publication]:
    """
    Resolve a public publication and execute operations inside
    its tenant-isolated transaction.

    Automatically restores the previous tenant context.

    Example:

        with public_tenant_context("my-publication") as publication:
            posts = Post.objects.filter(
                publication=publication
            )
    """

    with transaction.atomic():
        publication, activation = resolve_public_publication(slug)

        try:
            yield publication

        finally:
            deactivate_tenant(activation)



class PublicPublicationMixin:
    """
    DRF view mixin for public tenant endpoints.

    Resolves an active Publication and activates tenant isolation
    before authentication, permissions, throttling, and handlers.

    Requires ATOMIC_REQUESTS=True or an equivalent outer transaction
    covering the complete request lifecycle.

    Usage:

        class PublicPostListView(
            PublicPublicationMixin,
            generics.ListAPIView,
        ):
            ...

    The mixin restores tenant context after response finalization.
    """

    publication_slug_url_kwarg = "slug"

    publication: Publication
    _tenant_activation: TenantActivation | None = None

    def initial(self, request, *args, **kwargs):
        """
        Resolve and activate the tenant before DRF initialization.

        If DRF initialization fails, restore the previous tenant context.
        """

        slug = self.kwargs.get(
            self.publication_slug_url_kwarg,
            "",
        )

        self.publication, self._tenant_activation = (
            resolve_public_publication(slug)
        )

        try:
            super().initial(request, *args, **kwargs)

        except Exception:
            activation = self._tenant_activation
            self._tenant_activation = None

            if activation is not None:
                deactivate_tenant(activation)

            raise

    def finalize_response(self, request, response, *args, **kwargs):
        """
        Restore the previous tenant context after response finalization.
        """

        try:
            return super().finalize_response(
                request,
                response,
                *args,
                **kwargs,
            )

        finally:
            activation = self._tenant_activation
            self._tenant_activation = None

            if activation is not None:
                deactivate_tenant(activation)
