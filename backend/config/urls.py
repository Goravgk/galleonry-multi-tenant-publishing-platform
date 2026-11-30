from django.contrib import admin
from django.urls import include, path

from config.health import health_check

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/health/", health_check, name="health"),
    path("api/auth/", include("accounts.urls")),
    path("api/publications/", include("tenants.urls")),
    path("api/content/", include("content.urls")),
    path("api/public/", include("content.public_urls")),
]
