from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/publications/", include("tenants.urls")),
    path("api/content/", include("content.urls")),
    path("api/public/", include("content.public_urls")),
]
