from django.db import transaction

from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import SAFE_METHODS, IsAuthenticated

from accounts.permissions import (
    HasTenantPermission,
    IsTenantMember,
)
from content.models import Category, Tag
from content.serializers import (
    CategorySerializer,
    TagSerializer,
)
from tenants.cache import bump_publication_cache_version
from tenants.context import get_current_tenant_id


class BaseTenantTaxonomyViewSet(viewsets.ModelViewSet):
    """
    Base ViewSet for tenant-scoped taxonomy resources.

    Read permissions:
        - Any authenticated publication member.

    Write permissions:
        - Requires taxonomy.manage permission.
        - Intended for Owners and Editors.

    Tenant isolation:
        - ORM-level tenant filtering via fresh manager lookup per request.
        - PostgreSQL RLS enforcement.

    Tenant assignment:
        - Exclusively controlled by the server.

    Cache:
        - Invalidated only after successful transaction commit.
    """

    model = None
    required_tenant_permission = "taxonomy.manage"

    def get_tenant_id(self):
        """
        Resolve the active publication from centralized tenant context.
        """
        tenant_id = get_current_tenant_id()

        if tenant_id is None:
            raise PermissionDenied(
                "Active publication context is required."
            )

        return tenant_id

    def get_permissions(self):
        """
        Separate read permissions from write permissions.
        """
        if self.request.method in SAFE_METHODS:
            return [
                IsAuthenticated(),
                IsTenantMember(),
            ]

        return [
            IsAuthenticated(),
            IsTenantMember(),
            HasTenantPermission(),
        ]

    def get_queryset(self):
        """
        Restrict all taxonomy queries to the active tenant dynamically per request.
        """
        tenant_id = self.get_tenant_id()

        return self.model.objects.filter(
            tenant_id=tenant_id
        ).order_by("name")

    def perform_create(self, serializer):
        """
        Assign tenant ownership exclusively from server context.
        """
        tenant_id = self.get_tenant_id()

        serializer.save(
            tenant_id=tenant_id
        )

        transaction.on_commit(
            lambda tenant_id=tenant_id:
                bump_publication_cache_version(tenant_id)
        )

    def perform_update(self, serializer):
        """
        Update taxonomy and invalidate cache after commit.
        """
        tenant_id = self.get_tenant_id()

        serializer.save()

        transaction.on_commit(
            lambda tenant_id=tenant_id:
                bump_publication_cache_version(tenant_id)
        )

    def perform_destroy(self, instance):
        """
        Delete taxonomy and invalidate cache after commit.
        """
        tenant_id = self.get_tenant_id()

        instance.delete()

        transaction.on_commit(
            lambda tenant_id=tenant_id:
                bump_publication_cache_version(tenant_id)
        )


class CategoryViewSet(BaseTenantTaxonomyViewSet):
    """
    Category CRUD API.

    GET:
        Any authenticated publication member.

    POST, PUT, PATCH, DELETE:
        Requires taxonomy.manage permission.
    """

    model = Category
    serializer_class = CategorySerializer


class TagViewSet(BaseTenantTaxonomyViewSet):
    """
    Tag CRUD API.

    GET:
        Any authenticated publication member.

    POST, PUT, PATCH, DELETE:
        Requires taxonomy.manage permission.
    """

    model = Tag
    serializer_class = TagSerializer
