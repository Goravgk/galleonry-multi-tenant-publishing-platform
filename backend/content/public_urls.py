from django.urls import path

from content.feeds import publication_rss_feed, publication_sitemap
from content.public_views import (
    FeaturedPublicationsView,
    PublicPostDetailView,
    PublicPostListView,
    PublicPostReportView,
    PublicPublicationDetailView,
    PublicTaxonomiesView,
)
from content.sitemap_views import public_sitemap


app_name = "public_content"

urlpatterns = [
    path(
        "featured/",
        FeaturedPublicationsView.as_view(),
        name="featured-publications",
    ),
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
    path(
        "<slug:publication_slug>/rss/",
        publication_rss_feed,
        name="publication-rss",
    ),
    path(
        "<slug:publication_slug>/sitemap.xml",
        publication_sitemap,
        name="publication-sitemap",
    ),
    path(
        "sitemap/",
        public_sitemap,
        name="public-sitemap",
    ),
]
