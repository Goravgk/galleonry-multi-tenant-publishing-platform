from uuid import UUID
from django.db import models
from .context import get_current_tenant_id


class TenantAwareQuerySet(models.QuerySet):
    def for_tenant(
        self,
        tenant_id: UUID | str | None,
    ) -> "TenantAwareQuerySet":
        """
        Explicitly filter an unfiltered queryset by tenant.
        """
        if tenant_id is None:
            return self.none()

        return self.filter(tenant_id=tenant_id)


class TenantAwareManager(
    models.Manager.from_queryset(TenantAwareQuerySet)
):
    def get_queryset(self) -> TenantAwareQuerySet:
        queryset = super().get_queryset()

        tenant_id = get_current_tenant_id()

        if tenant_id is None:
            return queryset.none()

        return queryset.filter(tenant_id=tenant_id)

    def unfiltered(self) -> TenantAwareQuerySet:
        """
        Bypass ORM tenant filtering.

        Restricted to trusted system-level operations.
        Database RLS must independently enforce isolation.
        """
        return super().get_queryset()
