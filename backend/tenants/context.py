from contextlib import contextmanager
from contextvars import ContextVar, Token
from dataclasses import dataclass
from typing import Iterator
from uuid import UUID

from django.db import connection, transaction


_current_tenant_id: ContextVar[UUID | None] = ContextVar(
    "current_tenant_id",
    default=None,
)


@dataclass(frozen=True)
class TenantActivation:
    context_token: Token[UUID | None]
    previous_db_tenant_id: str | None


def _normalize_tenant_id(
    tenant_id: UUID | str | None,
) -> UUID | None:
    if tenant_id is None:
        return None

    if isinstance(tenant_id, UUID):
        return tenant_id

    return UUID(str(tenant_id))


def get_current_tenant_id() -> UUID | None:
    return _current_tenant_id.get()


def set_current_tenant_id(
    tenant_id: UUID | str | None,
) -> Token[UUID | None]:
    normalized_id = _normalize_tenant_id(tenant_id)
    return _current_tenant_id.set(normalized_id)


def reset_current_tenant_id(
    token: Token[UUID | None],
) -> None:
    _current_tenant_id.reset(token)


def clear_current_tenant_id() -> None:
    _current_tenant_id.set(None)


def activate_tenant(
    tenant_id: UUID | str,
) -> TenantActivation:
    """
    Activate tenant isolation in Python and PostgreSQL.

    Must run inside transaction.atomic().
    """
    if not connection.in_atomic_block:
        raise RuntimeError(
            "activate_tenant() must run inside transaction.atomic()."
        )

    normalized_id = _normalize_tenant_id(tenant_id)

    if normalized_id is None:
        raise ValueError("Tenant ID cannot be None.")

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT current_setting(
                'app.current_tenant_id',
                true
            )
            """
        )
        previous_db_id = cursor.fetchone()[0]

    context_token = _current_tenant_id.set(normalized_id)

    try:
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT set_config(
                    'app.current_tenant_id',
                    %s,
                    true
                )
                """,
                [str(normalized_id)],
            )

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
    Restore the previous Python and PostgreSQL tenant contexts.

    PostgreSQL automatically restores transaction-local settings
    when a savepoint or transaction rolls back.
    """
    try:
        if (
            connection.in_atomic_block
            and not connection.needs_rollback
        ):
            previous_value = (
                activation.previous_db_tenant_id
                if activation.previous_db_tenant_id is not None
                else ""
            )

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    )
                    """,
                    [previous_value],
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
    """
    with transaction.atomic():
        activation = activate_tenant(tenant_id)

        try:
            yield
        finally:
            deactivate_tenant(activation)
