from django.urls import path

from content.public_views import (
    PublicPostDetailView,
    PublicPostListView,
    PublicPostReportView,
    PublicPublicationDetailView,
    PublicTaxonomiesView,
)

app_name = "public_content"

urlpatterns = [
    path(
        "<slug:slug>/",
        PublicPublicationDetailView.as_view(),
        name="publication-detail",
    ),
    path(
        "<slug:slug>/posts/",
        PublicPostListView.as_view(),
        name="post-list",
    ),
    path(
        "<slug:slug>/posts/<str:post_slug>/",
        PublicPostDetailView.as_view(),
        name="post-detail",
    ),
    path(
        "<slug:slug>/posts/<str:post_slug>/report/",
        PublicPostReportView.as_view(),
        name="post-report",
    ),
    path(
        "<slug:slug>/taxonomies/",
        PublicTaxonomiesView.as_view(),
        name="taxonomies",
    ),
]
