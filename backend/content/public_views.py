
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

from django.conf import settings
from django.contrib.postgres.search import (
    SearchQuery,
    SearchRank,
    SearchVector,
)
from django.core.cache import cache
from django.db import connection, transaction
from django.db.models import Count, Q, QuerySet
from django.utils import timezone
from django.utils.decorators import method_decorator

from tenants.context import _current_tenant_id


from rest_framework import generics, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.settings import api_settings
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.throttling import SimpleRateThrottle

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
    PublicAuthorSerializer,
    PublicPostDetailSerializer,
    PublicPostListSerializer,
    PublicPublicationSerializer,
    PublicReportCreateSerializer,
    PublicTagSerializer,
)
from tenants.cache import (
    PUBLIC_FEATURED_CACHE_KEY,
    build_publication_cache_key,
    get_publication_slug_cache_version,
)
from tenants.context import (
    PublicPublicationMixin,
    public_tenant_context,
)
from tenants.models import Publication



PUBLIC_CACHE_TTL = 300

PUBLIC_POST_DETAIL_CACHE_PREFIX = "public_post_detail"



class PublicPostPagination(PageNumberPagination):
    """
    Pagination for public post listings.
    """

    page_size = 10
    page_size_query_param = "page_size"
    max_page_size = 50


class DynamicSimpleRateThrottle(SimpleRateThrottle):
    def get_rate(self):
        self.THROTTLE_RATES = api_settings.DEFAULT_THROTTLE_RATES
        return super().get_rate()

    def get_cache_key(self, request, view):
        ident = self.get_ident(request)
        if not ident:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": ident,
        }


class PublicReportThrottle(DynamicSimpleRateThrottle):
    scope = "public_report"


class PublicReadThrottle(DynamicSimpleRateThrottle):
    scope = "public_read"

class PublicContentMixin:
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = [PublicReadThrottle]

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


@method_decorator(transaction.non_atomic_requests, name="dispatch")
class PublicPublicationDetailView(
    PublicContentMixin,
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

        normalized_slug = (slug or "").strip().lower()
        version = get_publication_slug_cache_version(
            normalized_slug
        )
        cache_key = (
            f"pub:{normalized_slug}:v{version}:publication"
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(
                cached_data,
                status=status.HTTP_200_OK,
            )

        with public_tenant_context(normalized_slug) as publication:
            serializer = PublicPublicationSerializer(publication)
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



@method_decorator(transaction.non_atomic_requests, name="dispatch")
class PublicPostListView(
    PublicContentMixin,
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
        Read non-search public pages from the slug-versioned cache first.
        """

        normalized_slug = (kwargs.get("slug") or "").strip().lower()
        search_text = (
            request.query_params.get("q") or ""
        ).strip()
        cache_key = None

        if not search_text:
            paginator = self.pagination_class()
            page_size = paginator.get_page_size(request)
            if page_size is None:
                page_size = paginator.page_size

            page = (
                request.query_params.get("page") or "1"
            ).strip()
            category = (
                request.query_params.get("category") or ""
            ).strip().lower()
            tag = (
                request.query_params.get("tag") or ""
            ).strip().lower()
            version = get_publication_slug_cache_version(
                normalized_slug
            )
            cache_key = (
                f"pub:{normalized_slug}:v{version}:posts:"
                f"p{page}:ps{page_size}:cat{category}:tag{tag}"
            )

            cached_data = cache.get(cache_key)
            if cached_data is not None:
                return Response(
                    cached_data,
                    status=status.HTTP_200_OK,
                )

        with public_tenant_context(normalized_slug) as publication:
            self.publication = publication
            response = super().list(
                request,
                *args,
                **kwargs,
            )

        if cache_key and response.status_code == status.HTTP_200_OK:
            cache.set(
                cache_key,
                response.data,
                timeout=PUBLIC_CACHE_TTL,
            )

        return response



class PublicPostDetailView(
    PublicPublicationMixin,
    PublicContentMixin,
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

    return queryset



@method_decorator(transaction.non_atomic_requests, name="dispatch")
class PublicTaxonomiesView(
    PublicContentMixin,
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

        normalized_slug = (slug or "").strip().lower()
        version = get_publication_slug_cache_version(
            normalized_slug
        )
        minute = get_current_cache_minute()
        cache_key = (
            f"pub:{normalized_slug}:v{version}:taxonomies:m{minute}"
        )

        cached_data = cache.get(cache_key)

        if cached_data is not None:
            return Response(
                cached_data,
                status=status.HTTP_200_OK,
            )

        now = timezone.now()

        with public_tenant_context(normalized_slug) as publication:
            category_relation = _get_post_relation_name(
                "category",
            )
            tag_relation = _get_post_relation_name(
                "tags",
            )
            categories = _get_public_taxonomy_queryset(
                Category,
                publication,
                category_relation,
                now,
            )
            tags = _get_public_taxonomy_queryset(
                Tag,
                publication,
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
    """Return the client IP selected by the configured trusted proxy count."""
    num_proxies = settings.REST_FRAMEWORK.get("NUM_PROXIES", 1)
    xff = request.META.get("HTTP_X_FORWARDED_FOR", "")

    if xff and num_proxies > 0:
        ips = [ip.strip() for ip in xff.split(",")]
        return ips[-num_proxies] if len(ips) >= num_proxies else ips[0]

    return (request.META.get("REMOTE_ADDR") or "").strip()



class PublicPostReportView(
    PublicPublicationMixin,
    PublicContentMixin,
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


        with transaction.atomic():
            post = generics.get_object_or_404(
                self.get_published_posts_queryset()
                .select_for_update(of=("self",)),
                pk=post.pk,
            )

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

@method_decorator(transaction.non_atomic_requests, name="dispatch")
class FeaturedPublicationsView(
    PublicContentMixin,
    APIView,
):
    """
    GET /api/public/featured/

    Returns all publications with owner information
    and tenant-scoped published post counts.
    """

    CACHE_KEY = "public:featured_publications:v4"

    def get(self, request, *args, **kwargs) -> Response:
        force_refresh = request.query_params.get("refresh") == "1"

        if not force_refresh:
            cached_data = cache.get(self.CACHE_KEY)
            if cached_data is not None:
                return Response(cached_data, status=status.HTTP_200_OK)

        now = timezone.now()
        publications = (
            Publication.objects.select_related("owner")
            .order_by("-created_at")
        )

        results = []
        for publication in publications:
            owner = publication.owner
            owner_name = ""
            if owner:
                get_full_name = getattr(owner, "get_full_name", None)
                owner_name = (
                    get_full_name().strip()
                    if callable(get_full_name)
                    else getattr(owner, "full_name", "")
                ) or owner.email

            theme = (
                getattr(publication, "theme_config", None)
                or getattr(publication, "theme", None)
                or {}
            )
            if not isinstance(theme, dict):
                theme = {}

            logo = getattr(publication, "logo_url", None) or getattr(
                publication, "logo", None
            )
            logo_url = (
                logo.url
                if logo and hasattr(logo, "url")
                else logo or None
            )

            token = _current_tenant_id.set(publication.id)
            try:
                with transaction.atomic():
                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT set_config('app.current_tenant_id', %s, true);",
                            [str(publication.id)],
                        )

                    published_posts = Post.objects.filter(
                        tenant_id=publication.id,
                        status=Post.Status.PUBLISHED,
                    ).filter(
                        Q(published_at__isnull=True) | Q(published_at__lte=now)
                    )

                    published_posts_count = published_posts.count()
                    latest_articles = list(
                        published_posts.select_related("author").order_by(
                            "-published_at",
                            "-created_at",
                        )[:2]
                    )

                    latest_articles_data = [
                        {
                            "id": str(post.id),
                            "title": post.title,
                            "excerpt": post.excerpt,
                            "author_name": (
                                PublicAuthorSerializer(post.author).data[
                                    "display_name"
                                ]
                                if post.author
                                else ""
                            ),
                            "published_at": (
                                post.published_at.isoformat()
                                if post.published_at
                                else None
                            ),
                        }
                        for post in latest_articles
                    ]
            finally:
                _current_tenant_id.reset(token)

            results.append({
                "id": str(publication.id),
                "name": publication.name,
                "slug": publication.slug,
                "description": publication.description or "",
                "owner_name": owner_name,
                "logo_url": logo_url,
                "theme_config": theme,
                "published_posts_count": published_posts_count,
                "latest_articles": latest_articles_data,
                "created_at": (
                    publication.created_at.isoformat()
                    if publication.created_at
                    else None
                ),
            })

        payload = {
            "results": results,
            "count": len(results),
        }

        cache.set(self.CACHE_KEY, payload, timeout=PUBLIC_CACHE_TTL)
        return Response(payload, status=status.HTTP_200_OK)
