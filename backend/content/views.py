
from django.db import transaction
from django.db.models import Q

from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import (
    SAFE_METHODS,
    IsAuthenticated,
)

from accounts.permissions import (
    HasTenantPermission,
    IsTenantMember,
)

from content.models import (
    Category,
    Post,
    Tag,
)

from content.serializers import (
    CategorySerializer,
    PostSerializer,
    TagSerializer,
)

from tenants.cache import bump_publication_cache_version
from tenants.context import get_current_tenant_id


# ==========================================================
# BASE TENANT TAXONOMY VIEWSET
# ==========================================================

class BaseTenantTaxonomyViewSet(viewsets.ModelViewSet):
    """
    Base ViewSet for tenant-scoped taxonomy resources.

    Read:
        Any authenticated publication member.

    Write:
        Requires taxonomy.manage permission.

    Tenant isolation:
        ORM-level tenant filtering.
        PostgreSQL RLS enforcement.

    Cache:
        Invalidated after successful transaction commit.
    """

    model = None
    required_tenant_permission = "taxonomy.manage"

    def get_tenant_id(self):
        tenant_id = get_current_tenant_id()

        if tenant_id is None:
            raise PermissionDenied(
                "Active publication context is required."
            )

        return tenant_id

    def get_permissions(self):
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
        tenant_id = self.get_tenant_id()

        return self.model.objects.filter(
            tenant_id=tenant_id
        ).order_by("name")

    def perform_create(self, serializer):
        tenant_id = self.get_tenant_id()

        with transaction.atomic():
            serializer.save(
                tenant_id=tenant_id
            )

            transaction.on_commit(
                lambda tenant_id=tenant_id:
                    bump_publication_cache_version(tenant_id)
            )

    def perform_update(self, serializer):
        tenant_id = self.get_tenant_id()

        with transaction.atomic():
            serializer.save()

            transaction.on_commit(
                lambda tenant_id=tenant_id:
                    bump_publication_cache_version(tenant_id)
            )

    def perform_destroy(self, instance):
        tenant_id = self.get_tenant_id()

        with transaction.atomic():
            instance.delete()

            transaction.on_commit(
                lambda tenant_id=tenant_id:
                    bump_publication_cache_version(tenant_id)
            )


# ==========================================================
# CATEGORY VIEWSET
# ==========================================================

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


# ==========================================================
# TAG VIEWSET
# ==========================================================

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


# ==========================================================
# POST VIEWSET
# ==========================================================

class PostViewSet(viewsets.ModelViewSet):
    """
    Tenant-isolated Dashboard CRUD API for Posts.

    Features:
        - Tenant isolation
        - Role-based permissions
        - Post filtering
        - Search
        - Author filtering
        - Transaction-safe writes
        - Publication cache invalidation
    """

    model = Post
    serializer_class = PostSerializer

    permission_classes = [
        IsAuthenticated,
        HasTenantPermission,
    ]

    tenant_permission_map = {
        "GET": "post.view",
        "HEAD": "post.view",
        "OPTIONS": "post.view",
        "POST": "post.create",
        "PUT": "post.update_own",
        "PATCH": "post.update_own",
        "DELETE": "post.delete_own",
    }

    # ------------------------------------------------------
    # Tenant context
    # ------------------------------------------------------

    def _require_tenant_id(self):
        tenant_id = get_current_tenant_id()

        if tenant_id is None:
            tenant_id = getattr(
                self.request,
                "tenant_id",
                None,
            )

        if tenant_id is None:
            publication = getattr(
                self.request,
                "publication",
                None,
            )

            if publication is not None:
                tenant_id = publication.id

        if tenant_id is None:
            raise ValidationError(
                "Tenant context is missing."
            )

        return tenant_id

    # ------------------------------------------------------
    # Cache invalidation
    # ------------------------------------------------------

    def _invalidate_publication_cache(self, tenant_id):
        transaction.on_commit(
            lambda tenant_id=tenant_id:
                bump_publication_cache_version(tenant_id)
        )

    # ------------------------------------------------------
    # Queryset
    # ------------------------------------------------------

    def get_queryset(self):
        tenant_id = self._require_tenant_id()

        queryset = (
            Post.objects.filter(
                tenant_id=tenant_id
            )
            .select_related(
                "author",
                "category"
            )
            .prefetch_related(
                "tags"
            )
        )

        if self.action == "list":

            params = self.request.query_params

            # Status filter
            status_param = params.get("status")

            if status_param in {
                Post.Status.DRAFT,
                Post.Status.PUBLISHED,
                Post.Status.ARCHIVED,
            }:
                queryset = queryset.filter(
                    status=status_param
                )

            # Category filter
            category_slug = params.get("category")

            if category_slug:
                queryset = queryset.filter(
                    category__slug=category_slug
                )

            # Author filter
            author_param = params.get("author")

            if author_param == "me":
                queryset = queryset.filter(
                    author=self.request.user
                )

            # Search
            search_query = (
                params.get("search") or ""
            ).strip()

            if search_query:
                queryset = queryset.filter(
                    Q(title__icontains=search_query)
                    | Q(excerpt__icontains=search_query)
                )

        return queryset.order_by(
            "-updated_at",
            "-created_at"
        )

    # ------------------------------------------------------
    # Create
    # ------------------------------------------------------

    def perform_create(self, serializer):
        tenant_id = self._require_tenant_id()

        with transaction.atomic():

            post = serializer.save(
                tenant_id=tenant_id,
                author=self.request.user
            )

            if post.status == Post.Status.PUBLISHED:
                self._invalidate_publication_cache(
                    tenant_id
                )

    # ------------------------------------------------------
    # Update
    # ------------------------------------------------------

    def perform_update(self, serializer):
        tenant_id = self._require_tenant_id()

        was_published = (
            serializer.instance.status == Post.Status.PUBLISHED
        )

        with transaction.atomic():

            post = serializer.save()

            is_published = (
                post.status == Post.Status.PUBLISHED
            )

            if was_published or is_published:
                self._invalidate_publication_cache(
                    tenant_id
                )

    # ------------------------------------------------------
    # Delete
    # ------------------------------------------------------

    def perform_destroy(self, instance):
        tenant_id = self._require_tenant_id()

        was_published = (
            instance.status == Post.Status.PUBLISHED
        )

        with transaction.atomic():

            instance.delete()

            if was_published:
                self._invalidate_publication_cache(
                    tenant_id
                )
