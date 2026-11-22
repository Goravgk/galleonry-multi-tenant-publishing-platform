from django.db import transaction
from django.http import JsonResponse

from tenants.context import activate_tenant, deactivate_tenant
from tenants.models import Publication


class TenantResolutionMiddleware:
    """
    Resolves `X-Publication-Slug` on tenant-scoped API routes and activates
    both Python ContextVar and PostgreSQL transaction-local `app.current_tenant_id`.
    """

    TENANT_HEADER = "HTTP_X_PUBLICATION_SLUG"
    EXEMPT_PREFIXES = (
        "/admin/",
        "/api/auth/",
        "/api/publications/",
        "/api/public/",
        "/api/health/",
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        path = request.path
        normalized_path = path if path.endswith("/") else f"{path}/"

        if (
            request.method == "OPTIONS"
            or not normalized_path.startswith("/api/")
            or normalized_path.startswith(self.EXEMPT_PREFIXES)
        ):
            request.publication = None
            return self.get_response(request)

        slug = request.META.get(self.TENANT_HEADER, "").strip().lower()
        if not slug:
            return JsonResponse(
                {"detail": "Missing required X-Publication-Slug header."},
                status=400,
            )

        publication = (
            Publication.objects.filter(slug=slug, is_active=True)
            .only("id", "slug", "is_active")
            .first()
        )
        if publication is None:
            return JsonResponse(
                {"detail": f"Publication '{slug}' not found."},
                status=404,
            )

        request.publication = publication

        with transaction.atomic():
            activation = activate_tenant(publication.id)
            try:
                return self.get_response(request)
            finally:
                deactivate_tenant(activation)
