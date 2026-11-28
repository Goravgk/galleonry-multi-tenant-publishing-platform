
"""
Public Reader API views (unauthenticated).

Endpoints:
    GET  /api/public/<slug>/
    GET  /api/public/<slug>/posts/
    GET  /api/public/<slug>/posts/<post_slug>/
    GET  /api/public/<slug>/taxonomies/
    POST /api/public/<slug>/posts/<post_slug>/report/

Security & Isolation:
- Resolves Publication by public slug before activating tenant RLS.
- Activates Python ContextVar and PostgreSQL transaction-local RLS.
- Requires an active database transaction (ATOMIC_REQUESTS).
- Explicitly scopes content queries using tenant_id.
- Enforces lazy publishing.
- Uses explicit public serializers.
- Never exposes private author information.
- Report associations are injected server-side.
- Reporter IP is hashed server-side.
- Public reports are rate-limited.
- Uses tenant-versioned LocMemCache keys.
- Time-aware cache keys expose scheduled posts automatically.
"""

from __future__ import annotations

from django.contrib.postgres.search import (
    SearchQuery,
    SearchRank,
    SearchVector,
)
from django.core.cache import cache
from django.db.models import Count, Q, QuerySet
from django.http import Http404
from django.utils import timezone

from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from content.models import (
    Category,
    Post,
    Report,
    Tag,
    hash_reporter_ip,
)
from content.public_serializers import (
    PublicCategorySerializer,
    PublicPostDetailSerializer,
    PublicPostListSerializer,
    PublicPublicationSerializer,
    PublicReportCreateSerializer,
    PublicTagSerializer,
)
from tenants.cache import build_publication_cache_key
from tenants.context import (
    TenantActivation,
    deactivate_tenant,
    resolve_public_publication,
)
from tenants.models import Publication



PUBLIC_CACHE_TTL = 300

PUBLIC_POST_CACHE_PREFIX = "public_posts"
PUBLIC_POST_DETAIL_CACHE_PREFIX = "public_post_detail"
PUBLIC_PUBLICATION_CACHE_PREFIX = "public_publication"
PUBLIC_TAXONOMY_CACHE_PREFIX = "public_taxonomies"



class PublicPostPagination(PageNumberPagination):
    """
    Pagination for public post listings.
    """

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class PublicReportThrottle(ScopedRateThrottle):
    """
    Rate limit unauthenticated public abuse reports.

    Configure in settings.py:

        REST_FRAMEWORK = {
            "DEFAULT_THROTTLE_RATES": {
                "public_report": "10/hour",
            },
        }
    """

    scope = "public_report"



class PublicPublicationMixin:
    """
    Resolve the active publication and initialize tenant isolation.

    Execution order:

    1. Resolve Publication by public slug.
    2. Activate Python ContextVar.
    3. Activate PostgreSQL transaction-local RLS.
    4. Execute DRF authentication, throttling, and permissions.
    5. Execute the view handler.
    6. Restore the previous tenant context during finalization.

    Requires ATOMIC_REQUESTS=True or an explicit transaction.atomic()
    surrounding the complete request lifecycle.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    publication: Publication
    _tenant_activation: TenantActivation | None = None

    def initial(self, request, *args, **kwargs) -> None:
        """
        Activate tenant isolation before DRF throttles and permissions.
        """

        slug = (
            self.kwargs.get("slug") or ""
        ).strip().lower()

        if not slug:
            raise Http404("Publication not found.")

        self.publication, self._tenant_activation = (
            resolve_public_publication(slug)
        )

        try:
            super().initial(request, *args, **kwargs)

        except Exception:
            if self._tenant_activation is not None:
                deactivate_tenant(self._tenant_activation)
                self._tenant_activation = None

            raise

    def finalize_response(
        self,
        request,
        response,
        *args,
        **kwargs,
    ):
        """
        Restore previous Python and PostgreSQL tenant contexts.

        Runs after successful responses and handled DRF exceptions.
        """

        try:
            return super().finalize_response(
                request,
                response,
                *args,
                **kwargs,
            )

        finally:
            if self._tenant_activation is not None:
                deactivate_tenant(self._tenant_activation)
                self._tenant_activation = None

    def get_published_posts_queryset(
        self,
        now=None,
    ) -> QuerySet[Post]:
        """
        Return only publicly visible posts belonging to this publication.

        Explicit tenant filtering supplements PostgreSQL RLS.

        Drafts and future-scheduled posts are excluded.
        """

        current_time = now or timezone.now()

        return (
            Post.objects.filter(
                tenant_id=self.publication.id,
                status=Post.Status.PUBLISHED,
                published_at__isnull=False,
                published_at__lte=current_time,
            )
            .select_related(
                "author",
                "category",
            )
            .prefetch_related(
                "tags",
            )
        )



def get_publication_cache_key(
    publication: Publication,
    identifier: str,
    params: dict | None = None,
) -> str:
    """
    Generate a tenant-versioned public cache key.
    """

    return build_publication_cache_key(
        publication.id,
        identifier,
        params=params,
    )


def get_current_cache_minute() -> str:
    """
    Return a minute-resolution timestamp for time-sensitive cache keys.

    Scheduled posts and taxonomy counts become visible automatically
    when their publication time is reached.
    """

    return timezone.now().strftime("%Y%m%d%H%M")


class PublicPublicationDetailView(
    PublicPublicationMixin,
    APIView,
):
    """
    GET /api/public/<slug>/

    Returns:
    - Publication name
    - Public slug
    - Description
    - Logo
    - Theme configuration
    """

    def get(
        self,
        request,
        slug: str,
    ) -> Response:

        cache_key = get_publication_cache_key(
            self.publication,
            PUBLIC_PUBLICATION_CACHE_PREFIX,
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(
                cached_data,
                status=status.HTTP_200_OK,
            )

        serializer = PublicPublicationSerializer(
            self.publication,
        )

        data = serializer.data

        cache.set(
            cache_key,
            data,
            timeout=PUBLIC_CACHE_TTL,
        )

        return Response(
            data,
            status=status.HTTP_200_OK,
        )



class PublicPostListView(
    PublicPublicationMixin,
    generics.ListAPIView,
):
    """
    GET /api/public/<slug>/posts/

    Supported query parameters:

        ?page=1
        ?page_size=10
        ?category=technology
        ?tag=django
        ?q=django tutorials

    Features:
    - Tenant-scoped posts.
    - Lazy publishing.
    - Category filtering through Post.category.
    - Tag filtering through Post.tags.
    - PostgreSQL full-text search.
    - Pagination.
    - Tenant-versioned caching.
    """

    serializer_class = PublicPostListSerializer
    pagination_class = PublicPostPagination

    def get_queryset(self) -> QuerySet[Post]:

        queryset = self.get_published_posts_queryset()


        category_slug = (
            self.request.query_params.get("category") or ""
        ).strip().lower()

        if category_slug:
            queryset = queryset.filter(
                category__slug=category_slug,
            )


        tag_slug = (
            self.request.query_params.get("tag") or ""
        ).strip().lower()

        if tag_slug:
            queryset = queryset.filter(
                tags__slug=tag_slug,
            )


        search_text = (
            self.request.query_params.get("q") or ""
        ).strip()

        if search_text:

            search_vector = (
                SearchVector(
                    "title",
                    weight="A",
                    config="english",
                )
                + SearchVector(
                    "excerpt",
                    weight="B",
                    config="english",
                )
                + SearchVector(
                    "content_html",
                    weight="C",
                    config="english",
                )
            )

            search_query = SearchQuery(
                search_text,
                config="english",
                search_type="websearch",
            )

            queryset = (
                queryset
                .annotate(
                    search_document=search_vector,
                    search_rank=SearchRank(
                        search_vector,
                        search_query,
                    ),
                )
                .filter(
                    Q(search_document=search_query)
                    | Q(title__icontains=search_text)
                    | Q(excerpt__icontains=search_text)
                )
                .order_by(
                    "-search_rank",
                    "-published_at",
                    "-created_at",
                )
            )

        else:
            queryset = queryset.order_by(
                "-published_at",
                "-created_at",
            )

        return queryset.distinct()

    def list(
        self,
        request,
        *args,
        **kwargs,
    ) -> Response:
        """
        Cache paginated public post responses.

        Cache key includes:
        - Publication version
        - Current minute
        - Page
        - Page size
        - Category
        - Tag
        - Search query
        """

        cache_params = {
            "minute": get_current_cache_minute(),
            "page": request.query_params.get(
                "page",
                "1",
            ),
            "page_size": request.query_params.get(
                "page_size",
                str(self.pagination_class.page_size),
            ),
            "category": (
                request.query_params.get("category") or ""
            ).strip().lower(),
            "tag": (
                request.query_params.get("tag") or ""
            ).strip().lower(),
            "q": (
                request.query_params.get("q") or ""
            ).strip(),
        }

        cache_key = get_publication_cache_key(
            self.publication,
            PUBLIC_POST_CACHE_PREFIX,
            params=cache_params,
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(
                cached_data,
                status=status.HTTP_200_OK,
            )

        response = super().list(
            request,
            *args,
            **kwargs,
        )

        if response.status_code == status.HTTP_200_OK:
            cache.set(
                cache_key,
                response.data,
                timeout=PUBLIC_CACHE_TTL,
            )

        return response



class PublicPostDetailView(
    PublicPublicationMixin,
    APIView,
):
    """
    GET /api/public/<slug>/posts/<post_slug>/

    Returns one publicly readable post.

    Drafts, archived posts, future-scheduled posts, and
    cross-tenant posts return 404.
    """

    def get(
        self,
        request,
        slug: str,
        post_slug: str,
    ) -> Response:

        normalized_slug = (
            post_slug or ""
        ).strip().lower()

        cache_params = {
            "minute": get_current_cache_minute(),
        }

        cache_key = get_publication_cache_key(
            self.publication,
            f"{PUBLIC_POST_DETAIL_CACHE_PREFIX}:{normalized_slug}",
            params=cache_params,
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(
                cached_data,
                status=status.HTTP_200_OK,
            )

        post = generics.get_object_or_404(
            self.get_published_posts_queryset(),
            slug=normalized_slug,
        )

        serializer = PublicPostDetailSerializer(post)

        data = serializer.data

        cache.set(
            cache_key,
            data,
            timeout=PUBLIC_CACHE_TTL,
        )

        return Response(
            data,
            status=status.HTTP_200_OK,
        )


def _get_post_relation_name(field_name: str) -> str:
    """
    Resolve the reverse query relationship from Post metadata.

    Supports Category ForeignKey and Tag ManyToMany relationships
    without assuming that their reverse query names are identical.
    """

    field = Post._meta.get_field(field_name)

    return field.related_query_name()


def _get_public_taxonomy_queryset(
    model,
    publication: Publication,
    relation_name: str,
    now,
):
    """
    Return tenant-scoped taxonomy with published post counts.

    Counts include only:
    - Posts belonging to the active publication.
    - Published posts.
    - Posts whose publication time has arrived.
    """

    tenant_filter = {
        f"{relation_name}__tenant_id": publication.id,
    }

    status_filter = {
        f"{relation_name}__status": Post.Status.PUBLISHED,
    }

    published_at_filter = {
        f"{relation_name}__published_at__isnull": False,
    }

    time_filter = {
        f"{relation_name}__published_at__lte": now,
    }

    published_filter = Q(
        **tenant_filter,
        **status_filter,
        **published_at_filter,
        **time_filter,
    )

    queryset = (
        model.objects.filter(
            tenant_id=publication.id,
        )
        .annotate(
            post_count=Count(
                relation_name,
                filter=published_filter,
                distinct=True,
            )
        )
        .order_by("name")
    )

    try:
        model._meta.get_field("is_active")
    except Exception:
        pass
    else:
        queryset = queryset.filter(is_active=True)

    return queryset



class PublicTaxonomiesView(
    PublicPublicationMixin,
    APIView,
):
    """
    GET /api/public/<slug>/taxonomies/

    Returns tenant-scoped categories and tags.

    Each taxonomy object includes a database-annotated post_count.

    Counts exclude drafts and future-scheduled posts.
    """

    def get(
        self,
        request,
        slug: str,
    ) -> Response:

        now = timezone.now()

        cache_params = {
            "minute": now.strftime("%Y%m%d%H%M"),
        }

        cache_key = get_publication_cache_key(
            self.publication,
            PUBLIC_TAXONOMY_CACHE_PREFIX,
            params=cache_params,
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(
                cached_data,
                status=status.HTTP_200_OK,
            )

        category_relation = _get_post_relation_name(
            "category",
        )

        tag_relation = _get_post_relation_name(
            "tags",
        )

        categories = _get_public_taxonomy_queryset(
            Category,
            self.publication,
            category_relation,
            now,
        )

        tags = _get_public_taxonomy_queryset(
            Tag,
            self.publication,
            tag_relation,
            now,
        )

        data = {
            "categories": PublicCategorySerializer(
                categories,
                many=True,
            ).data,
            "tags": PublicTagSerializer(
                tags,
                many=True,
            ).data,
        }

        cache.set(
            cache_key,
            data,
            timeout=PUBLIC_CACHE_TTL,
        )

        return Response(
            data,
            status=status.HTTP_200_OK,
        )


def _extract_client_ip(request) -> str:
    """
    Extract the client IP address.

    X-Forwarded-For is used when the application is behind a
    trusted reverse proxy configured to overwrite that header.

    Otherwise REMOTE_ADDR is used.

    Do not trust arbitrary client-supplied forwarded headers.
    """

    forwarded_for = request.META.get(
        "HTTP_X_FORWARDED_FOR",
        "",
    )

    if forwarded_for:
        return forwarded_for.split(",", 1)[0].strip()

    return request.META.get(
        "REMOTE_ADDR",
        "",
    ).strip()



class PublicPostReportView(
    PublicPublicationMixin,
    APIView,
):
    """
    POST /api/public/<slug>/posts/<post_slug>/report/

    Allows unauthenticated readers to report published posts.

    Security:
    - Publication resolved from URL slug.
    - Post resolved within the active tenant.
    - Only published posts can be reported.
    - Tenant and Post associations are server-controlled.
    - Reporter IP hash is server-generated.
    - Duplicate open reports from the same IP hash are rejected.
    - Requests are rate-limited.
    """

    throttle_classes = [PublicReportThrottle]

    def post(
        self,
        request,
        slug: str,
        post_slug: str,
    ) -> Response:

        normalized_slug = (
            post_slug or ""
        ).strip().lower()


        post = generics.get_object_or_404(
            self.get_published_posts_queryset(),
            slug=normalized_slug,
        )


        serializer = PublicReportCreateSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )


        raw_ip = _extract_client_ip(request)

        ip_hash = hash_reporter_ip(raw_ip)


        if ip_hash and Report.objects.filter(
            tenant_id=self.publication.id,
            post=post,
            reporter_ip_hash=ip_hash,
            status=Report.Status.OPEN,
        ).exists():

            return Response(
                {
                    "detail": (
                        "You have already reported this post."
                    ),
                },
                status=status.HTTP_429_TOO_MANY_REQUESTS,
            )


        report = serializer.save(
            tenant=self.publication,
            post=post,
            reporter_ip_hash=ip_hash,
        )

        return Response(
            {
                "detail": "Report submitted successfully.",
                "report": PublicReportCreateSerializer(
                    report,
                ).data,
            },
            status=status.HTTP_201_CREATED,
        )
