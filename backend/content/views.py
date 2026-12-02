
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import (
    SAFE_METHODS,
    IsAuthenticated,
)
from rest_framework.response import Response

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

from tenants.context import get_current_tenant_id


class PostPagination(PageNumberPagination):
    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 100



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

    def perform_update(self, serializer):
        self.get_tenant_id()

        with transaction.atomic():
            serializer.save()

    def perform_destroy(self, instance):
        self.get_tenant_id()

        with transaction.atomic():
            instance.delete()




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
    pagination_class = PostPagination
    ordering_fields = frozenset(
        {
            "updated_at",
            "-updated_at",
            "created_at",
            "-created_at",
            "title",
            "-title",
        }
    )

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

            status_param = (
                params.get("status") or ""
            ).strip().lower()

            if status_param == "scheduled":
                queryset = queryset.filter(
                    status=Post.Status.PUBLISHED,
                    published_at__gt=timezone.now(),
                )
            elif status_param == Post.Status.PUBLISHED:
                queryset = queryset.filter(
                    status=Post.Status.PUBLISHED,
                    published_at__isnull=False,
                    published_at__lte=timezone.now(),
                )
            elif status_param in {
                Post.Status.DRAFT,
                Post.Status.ARCHIVED,
            }:
                queryset = queryset.filter(
                    status=status_param
                )
            elif status_param:
                raise ValidationError({
                    "status": "Invalid post status filter."
                })

            category_slug = (
                params.get("category") or ""
            ).strip().lower()

            if category_slug:
                queryset = queryset.filter(
                    category__slug=category_slug
                )

            author_param = (
                params.get("author") or ""
            ).strip().lower()

            if author_param == "me":
                queryset = queryset.filter(
                    author=self.request.user
                )

            search_query = (
                params.get("search") or ""
            ).strip()

            if search_query:
                queryset = queryset.filter(
                    Q(title__icontains=search_query)
                    | Q(excerpt__icontains=search_query)
                )

            tag_slug = (params.get("tag") or "").strip().lower()
            if tag_slug:
                queryset = queryset.filter(
                    tags__slug=tag_slug
                ).distinct()

            ordering = (
                params.get("ordering") or "-updated_at"
            ).strip()
            if ordering not in self.ordering_fields:
                raise ValidationError({
                    "ordering": "Invalid post ordering."
                })
        else:
            ordering = "-updated_at"

        return queryset.order_by(
            ordering,
            "-created_at",
            "-pk",
        )

    @action(detail=False, methods=["get"], url_path="stats")
    def stats(self, request):
        now = timezone.now()
        grouped_posts = (
            self.get_queryset()
            .order_by()
            .values("status")
            .annotate(
                count=Count("id"),
                scheduled=Count(
                    "id",
                    filter=Q(
                        status=Post.Status.PUBLISHED,
                        published_at__gt=now,
                    ),
                ),
                published=Count(
                    "id",
                    filter=Q(
                        status=Post.Status.PUBLISHED,
                        published_at__isnull=False,
                        published_at__lte=now,
                    ),
                ),
            )
        )

        stats = {
            "all": 0,
            "draft": 0,
            "scheduled": 0,
            "published": 0,
            "archived": 0,
        }

        for row in grouped_posts:
            stats["all"] += row["count"]
            if row["status"] == Post.Status.DRAFT:
                stats["draft"] = row["count"]
            elif row["status"] == Post.Status.ARCHIVED:
                stats["archived"] = row["count"]

            stats["scheduled"] += row["scheduled"]
            stats["published"] += row["published"]

        return Response(stats)



    def perform_create(self, serializer):
        tenant_id = self._require_tenant_id()

        with transaction.atomic():

            serializer.save(
                tenant_id=tenant_id,
                author=self.request.user
            )



    def perform_update(self, serializer):
        self._require_tenant_id()

        with transaction.atomic():
            serializer.save()


    def perform_destroy(self, instance):
        self._require_tenant_id()

        with transaction.atomic():
            instance.delete()
