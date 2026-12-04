from django.db import transaction
from django.db.models import OuterRef, Subquery
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.exceptions import NotFound, PermissionDenied, ValidationError
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.models import Membership, User
from accounts.permissions import DEMO_BLOCKED_ACTIONS, is_demo_user, role_can

from .models import Publication
from .serializers import (
    MembershipCreateSerializer,
    MembershipReadSerializer,
    MembershipRoleUpdateSerializer,
    PublicationSerializer,
)

DEMO_ADMIN_BLOCKED_MSG = (
    "Administrative and destructive actions are disabled on public demo accounts."
)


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
        if is_demo_user(self.request.user):
            raise PermissionDenied(
                "Creating new publications is disabled on public demo accounts."
            )

        publication = serializer.save(owner=self.request.user)
        Membership.objects.create(
            user=self.request.user,
            publication=publication,
            role=Membership.Role.OWNER,
        )
        publication.my_role = Membership.Role.OWNER


class PublicationDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    GET    /api/publications/<slug>/ -> Retrieve publication details.
    PATCH  /api/publications/<slug>/ -> Update publication settings.
    DELETE /api/publications/<slug>/ -> Deactivate a publication (owner only).
    """

    serializer_class = PublicationSerializer
    permission_classes = [permissions.IsAuthenticated]
    lookup_field = "slug"
    http_method_names = [
        "get",
        "patch",
        "delete",
        "head",
        "options",
    ]

    def get_queryset(self):
        return _publications_for_user(self.request.user)

    def get_object(self):
        publication = super().get_object()
        action = {
            "PATCH": "publication.update",
            "DELETE": "publication.delete",
        }.get(self.request.method, "publication.view")

        if is_demo_user(self.request.user) and action in DEMO_BLOCKED_ACTIONS:
            raise PermissionDenied(DEMO_ADMIN_BLOCKED_MSG)

        if not role_can(publication.my_role, action):
            raise PermissionDenied(
                "You do not have permission to perform this action."
            )

        return publication

    def perform_destroy(self, instance):
        with transaction.atomic():
            instance.is_active = False
            instance.save(update_fields=["is_active", "updated_at"])


def _publication_for_member_action(user, slug, action):
    publication = get_object_or_404(
        _publications_for_user(user),
        slug=slug,
    )

    if is_demo_user(user) and action in DEMO_BLOCKED_ACTIONS:
        raise PermissionDenied(DEMO_ADMIN_BLOCKED_MSG)

    if not role_can(publication.my_role, action):
        raise PermissionDenied(
            "You do not have permission to perform this action."
        )

    return publication


class PublicationMembersView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request, slug):
        publication = _publication_for_member_action(
            request.user,
            slug,
            "member.view",
        )
        memberships = (
            Membership.objects.filter(publication=publication)
            .select_related("user")
            .order_by("created_at", "pk")
        )

        return Response(
            MembershipReadSerializer(memberships, many=True).data,
            status=status.HTTP_200_OK,
        )

    def post(self, request, slug):
        publication = _publication_for_member_action(
            request.user,
            slug,
            "member.invite",
        )
        serializer = MembershipCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = User.objects.filter(
            email__iexact=serializer.validated_data["email"],
            is_active=True,
        ).first()

        if user is None:
            raise NotFound({
                "email": "No active account exists with this email."
            })

        membership, created = Membership.objects.get_or_create(
            publication=publication,
            user=user,
            defaults={"role": serializer.validated_data["role"]},
        )

        if not created:
            raise ValidationError({
                "email": "This user is already a publication member."
            })

        return Response(
            MembershipReadSerializer(membership).data,
            status=status.HTTP_201_CREATED,
        )


class PublicationMemberDetailView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, slug, membership_id):
        publication = _publication_for_member_action(
            request.user,
            slug,
            "member.update_role",
        )

        with transaction.atomic():
            membership = get_object_or_404(
                Membership.objects.select_for_update().select_related("user"),
                publication=publication,
                pk=membership_id,
            )

            if membership.user_id == publication.owner_id:
                raise ValidationError(
                    "The publication owner cannot be assigned another role."
                )

            serializer = MembershipRoleUpdateSerializer(
                membership,
                data=request.data,
                partial=True,
            )
            serializer.is_valid(raise_exception=True)
            membership = serializer.save()

        return Response(
            MembershipReadSerializer(membership).data,
            status=status.HTTP_200_OK,
        )

    def delete(self, request, slug, membership_id):
        publication = _publication_for_member_action(
            request.user,
            slug,
            "member.remove",
        )
        membership = get_object_or_404(
            Membership.objects.select_related("user"),
            publication=publication,
            pk=membership_id,
        )

        if membership.user_id == publication.owner_id:
            raise ValidationError(
                "The publication owner cannot be removed."
            )

        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
