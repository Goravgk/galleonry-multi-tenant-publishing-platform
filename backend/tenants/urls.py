from django.urls import path
from .views import (
    PublicationDetailView,
    PublicationListCreateView,
    PublicationMemberDetailView,
    PublicationMembersView,
)

urlpatterns = [
    path("", PublicationListCreateView.as_view(), name="publication-list-create"),
    path(
        "<slug:slug>/members/",
        PublicationMembersView.as_view(),
        name="publication-members",
    ),
    path(
        "<slug:slug>/members/<uuid:membership_id>/",
        PublicationMemberDetailView.as_view(),
        name="publication-member-detail",
    ),
    path("<slug:slug>/", PublicationDetailView.as_view(), name="publication-detail"),
]
