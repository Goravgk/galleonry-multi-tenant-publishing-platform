from django.urls import include, path
from rest_framework.routers import DefaultRouter

from content.views import CategoryViewSet, PostViewSet, TagViewSet
from content.views_media import (
    CloudinarySignView,
    MediaCollectionView,
    MediaDetailView,
)

app_name = "content"

router = DefaultRouter()
router.register(r"categories", CategoryViewSet, basename="category")
router.register(r"tags", TagViewSet, basename="tag")
router.register(r"posts", PostViewSet, basename="post")

urlpatterns = [
    path("", include(router.urls)),
    path(
        "media/signature/",
        CloudinarySignView.as_view(),
        name="media-signature",
    ),
    path(
        "media/",
        MediaCollectionView.as_view(),
        name="media-list-create",
    ),
    path(
        "media/<uuid:pk>/",
        MediaDetailView.as_view(),
        name="media-detail",
    ),
]
