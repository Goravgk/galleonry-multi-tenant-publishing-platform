
import logging

from django.db import connections, transaction
from django.utils import timezone

from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from tenants.models import Publication
from content.models import Post


logger = logging.getLogger(__name__)


@api_view(["GET"])
@permission_classes([AllowAny])
def public_sitemap(request):
    """
    Returns published articles across all public Galleonry publications.

    Security:
    - Publication IDs are resolved server-side.
    - No tenant ID is accepted from the client.
    - Each publication's posts are queried inside an atomic transaction.
    - Transaction-local PostgreSQL RLS context is set before querying posts.
    - Uses the default runtime database connection (app_user).
    """

    now = timezone.now()
    results = []

    # Publication has no restrictive RLS.
    # Resolve tenant identifiers before querying tenant-owned content.
    publications = list(
        Publication.objects.using("default")
        .only("id", "slug")
        .values("id", "slug")
    )

    for publication in publications:

        publication_id = publication["id"]
        publication_slug = publication["slug"]

        # Each publication gets its own transaction-local tenant context.
        with transaction.atomic(using="default"):

            with connections["default"].cursor() as cursor:
                cursor.execute(
                    """
                    SELECT set_config(
                        'app.current_tenant_id',
                        %s,
                        true
                    )
                    """,
                    [str(publication_id)],
                )

            # IMPORTANT:
            # Evaluate the queryset inside the atomic transaction.
            # FORCE ROW LEVEL SECURITY restricts these results to
            # the current publication.
            posts = (
                Post.objects.using("default")
                .filter(
                    publication_id=publication_id,
                    status="published",
                    published_at__lte=now,
                )
                .values(
                    "slug",
                    "published_at",
                    "updated_at",
                )
                .iterator(chunk_size=500)
            )

            for post in posts:
                results.append({
                    "publication_slug": publication_slug,
                    "slug": post["slug"],
                    "published_at": post["published_at"],
                    "updated_at": post["updated_at"],
                })

    return Response(results)
