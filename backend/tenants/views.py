from django.db import transaction
from django.db.models import OuterRef, Subquery
from rest_framework import generics, permissions
from rest_framework.exceptions import PermissionDenied
from rest_framework.throttling import ScopedRateThrottle

from accounts.models import Membership
from accounts.permissions import role_can

from .models import Publication
from .serializers import PublicationSerializer


def _publications_for_user(user):
    """Return active publications the user belongs to, annotated with `my_role`."""
    role_subquery = Membership.objects.filter(
        publication=OuterRef("pk"),
        user=user,
    ).values("role")[:1]

    return (
        Publication.objects.filter(
            memberships__user=user,
            is_active=True,
        )
        .annotate(my_role=Subquery(role_subquery))
        .distinct()
    )


class PublicationListCreateView(generics.ListCreateAPIView):
    """
    GET  /api/publications/ -> List active publications where current user is a member.
    POST /api/publications/ -> Create a new publication and assign creator as Owner.
    """

    serializer_class = PublicationSerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_throttles(self):
        if self.request.method == "POST":
            self.throttle_scope = "publication_create"
            return [ScopedRateThrottle()]
        return super().get_throttles()

    def get_queryset(self):
        return _publications_for_user(self.request.user).order_by("-created_at")

    @transaction.atomic
    def perform_create(self, serializer):
        publication = serializer.save(owner=self.request.user)
        Membership.objects.create(
            user=self.request.user,
            publication=publication,
            role=Membership.Role.OWNER,
        )
        publication.my_role = Membership.Role.OWNER


class PublicationDetailView(generics.RetrieveUpdateAPIView):
    """
    GET   /api/publications/<slug>/ -> Retrieve publication details (members only).
    PATCH /api/publications/<slug>/ -> Update publication settings (authorized roles only).
    """

    serializer_class = PublicationSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "slug"
    http_method_names = ["get", "patch", "head", "options"]

    def get_queryset(self):
        return _publications_for_user(self.request.user)

    def get_object(self):
        publication = super().get_object()  
        action = (
            "publication.update"
            if self.request.method == "PATCH"
            else "publication.view"
        )
        if not role_can(publication.my_role, action):
            raise PermissionDenied("You do not have permission to perform this action.")
        return publication
