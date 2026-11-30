
import logging
import time
import uuid

from urllib.parse import urlsplit

import cloudinary
import cloudinary.api
import cloudinary.uploader
import cloudinary.utils

from django.conf import settings
from django.db import transaction
from django.db.models import Q

from rest_framework import serializers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from accounts.permissions import HasTenantPermission,get_user_role, role_can
from rest_framework.exceptions import PermissionDenied

from tenants.context import get_current_tenant_id

from content.models import Media
from content.serializers import (
    CloudinarySignSerializer,
    MediaSerializer,
)

logger = logging.getLogger(__name__)

MAX_UPLOAD_BYTES = 5 * 1024 * 1024

ALLOWED_FORMATS = [
    "avif",
    "jpg",
    "jpeg",
    "png",
    "webp",
    "gif",
]

ALLOWED_RESOURCE_TYPES = [
    "image",
]

MEDIA_ORDERING_FIELDS = frozenset(
    {
        "alt_text",
        "-alt_text",
        "bytes",
        "-bytes",
        "created_at",
        "-created_at",
        "format",
        "-format",
    }
)


class MediaPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


def get_active_publication(request):
    """
    Get active publication and verify PostgreSQL tenant context.

    HasTenantPermission handles authentication and RBAC.
    This helper additionally verifies that request.publication
    matches the active database tenant context.
    """

    publication = getattr(
        request,
        "publication",
        None,
    )

    if publication is None:
        raise serializers.ValidationError(
            "Active publication context is required."
        )

    current_tenant_id = get_current_tenant_id()

    if (
        current_tenant_id is None
        or str(current_tenant_id) != str(publication.id)
    ):
        raise serializers.ValidationError(
            "Database tenant context is missing or mismatched."
        )

    return publication


def get_cloudinary_config():
    """
    Apply Django Cloudinary settings when provided and validate the config.
    """

    configured_values = (
        settings.CLOUDINARY_CLOUD_NAME,
        settings.CLOUDINARY_API_KEY,
        settings.CLOUDINARY_API_SECRET,
    )

    if all(configured_values):
        cloudinary.config(
            cloud_name=configured_values[0],
            api_key=configured_values[1],
            api_secret=configured_values[2],
        )

    cloud = cloudinary.config()

    if not all([
        cloud.cloud_name,
        cloud.api_key,
        cloud.api_secret,
    ]):
        raise RuntimeError(
            "Cloudinary credentials are not configured."
        )

    return cloud


def validate_cloudinary_url(url):
    """
    Accept only HTTPS Cloudinary delivery URLs.
    """

    if not isinstance(url, str):
        return False

    try:
        parsed = urlsplit(url)

        return (
            parsed.scheme == "https"
            and parsed.hostname == "res.cloudinary.com"
            and parsed.username is None
            and parsed.password is None
            and parsed.port is None
        )

    except (TypeError, ValueError):
        return False


def validate_public_id(public_id, publication):
    """
    Prevent cross-publication asset references.
    """

    expected_prefix = (
        f"publications/{publication.id}/"
    )

    if not public_id.startswith(expected_prefix):
        raise serializers.ValidationError({
            "public_id": (
                "Asset does not belong to the active publication."
            )
        })


def validate_cloudinary_resource(resource, public_id):
    """
    Validate metadata obtained from Cloudinary Admin API.

    Never trust metadata supplied by the browser.
    """

    if not isinstance(resource, dict):
        raise serializers.ValidationError(
            "Invalid Cloudinary asset metadata."
        )

    if resource.get("public_id") != public_id:
        raise serializers.ValidationError(
            "Cloudinary public_id mismatch."
        )

    if resource.get("resource_type") != "image":
        raise serializers.ValidationError(
            "Only image assets are allowed."
        )

    if resource.get("type") != "upload":
        raise serializers.ValidationError(
            "Invalid Cloudinary asset type."
        )

    secure_url = resource.get("secure_url", "")

    if not validate_cloudinary_url(secure_url):
        raise serializers.ValidationError(
            "Invalid Cloudinary delivery URL."
        )

    file_size = resource.get("bytes", 0)

    if (
        not isinstance(file_size, int)
        or isinstance(file_size, bool)
        or not 0 < file_size <= MAX_UPLOAD_BYTES
    ):
        raise serializers.ValidationError(
            "Image exceeds the allowed file size."
        )

    raw_format = resource.get(
        "format",
        "",
    )

    if not isinstance(raw_format, str):
        raise serializers.ValidationError(
            "Unsupported image format."
        )

    image_format = raw_format.lower()

    if image_format not in ALLOWED_FORMATS:
        raise serializers.ValidationError(
            "Unsupported image format."
        )

    width = resource.get("width")
    height = resource.get("height")

    if any(
        dimension is not None
        and (
            not isinstance(dimension, int)
            or isinstance(dimension, bool)
        )
        for dimension in (width, height)
    ):
        raise serializers.ValidationError(
            "Invalid image dimensions."
        )

    return {
        "secure_url": secure_url,
        "resource_type": "image",
        "format": image_format,
        "width": width,
        "height": height,
        "bytes": file_size,
    }


class MediaUploadConfirmSerializer(serializers.Serializer):
    """
    Client submits only public_id and optional alt_text.

    All asset metadata is obtained from Cloudinary.
    """

    public_id = serializers.CharField(
        max_length=255,
    )

    alt_text = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=255,
    )


class CloudinarySignView(APIView):

    permission_classes = [
        IsAuthenticated,
        HasTenantPermission,
    ]

    required_tenant_permission = "media.upload"

    def post(self, request):
        """
        Generate a signed Cloudinary upload payload.

        The server generates the public_id so the client
        cannot select another publication's folder.
        """
        publication = get_active_publication(request)

        serializer = CloudinarySignSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        resource_type = serializer.validated_data.get(
            "resource_type",
            "image",
        )

        folder_suffix = serializer.validated_data.get(
            "folder_suffix",
            "posts",
        )

        if folder_suffix == "branding" and not role_can(
            get_user_role(request.user, publication.id),
            "publication.update",
        ):
            raise PermissionDenied(
                "Only publication owners can upload branding assets."
            )

        if resource_type not in ALLOWED_RESOURCE_TYPES:
            raise serializers.ValidationError({
                "resource_type": "Unsupported resource type."
            })

        try:
            cloud = get_cloudinary_config()

        except RuntimeError as exc:
            return Response(
                {"detail": str(exc)},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        timestamp = int(time.time())

        folder = f"publications/{publication.id}/{folder_suffix}"

        public_id = (
            f"publications/{publication.id}/"
            f"{folder_suffix}/{uuid.uuid4().hex}"
        )

        params_to_sign = {
            "timestamp": timestamp,
            "public_id": public_id,
            "folder": folder,
            "overwrite": "false",
        }

        signature = cloudinary.utils.api_sign_request(
            params_to_sign,
            cloud.api_secret,
        )

        upload_url = (
            f"https://api.cloudinary.com/v1_1/"
            f"{cloud.cloud_name}/"
            f"{resource_type}/upload"
        )

        return Response(
            {
                "cloud_name": cloud.cloud_name,
                "api_key": cloud.api_key,
                "timestamp": timestamp,
                "signature": signature,
                "public_id": public_id,
                "folder": folder,
                "resource_type": resource_type,
                "upload_url": upload_url,
                "overwrite": False,
                "allowed_formats": ALLOWED_FORMATS,
                "max_file_size": MAX_UPLOAD_BYTES,
            },
            status=status.HTTP_200_OK,
        )


class MediaCollectionView(APIView):

    permission_classes = [
        IsAuthenticated,
        HasTenantPermission,
    ]

    tenant_permission_map = {
        "GET": "media.upload",
        "POST": "media.upload",
    }

    def get(self, request):
        """
        List media belonging to the active publication.
        """

        publication = get_active_publication(request)

        media = (
            Media.objects
            .filter(tenant=publication)
            .select_related("uploaded_by")
        )

        search = (request.query_params.get("search") or "").strip()
        if search:
            media = media.filter(
                Q(public_id__icontains=search)
                | Q(alt_text__icontains=search)
                | Q(format__icontains=search)
            )

        ordering = request.query_params.get("ordering") or "-created_at"
        if ordering not in MEDIA_ORDERING_FIELDS:
            raise serializers.ValidationError({
                "ordering": "Invalid media ordering."
            })

        media = media.order_by(ordering, "-pk")
        paginator = MediaPagination()
        page = paginator.paginate_queryset(media, request, view=self)

        serializer = MediaSerializer(
            page,
            many=True,
            context={"request": request},
        )

        return paginator.get_paginated_response(serializer.data)

    def post(self, request):
        """
        Confirm Cloudinary upload and save verified metadata.
        """

        publication = get_active_publication(request)

        serializer = MediaUploadConfirmSerializer(
            data=request.data,
        )

        serializer.is_valid(
            raise_exception=True,
        )

        public_id = serializer.validated_data[
            "public_id"
        ]

        alt_text = serializer.validated_data.get(
            "alt_text",
            "",
        )

        validate_public_id(
            public_id,
            publication,
        )

        try:
            get_cloudinary_config()

            cloudinary_resource = cloudinary.api.resource(
                public_id,
                resource_type="image",
                type="upload",
            )

        except cloudinary.exceptions.NotFound:
            return Response(
                {
                    "detail": (
                        "Cloudinary asset could not be verified."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        except cloudinary.exceptions.Error:
            logger.exception(
                "Cloudinary verification failed for media %s.",
                public_id,
            )
            return Response(
                {"detail": "Cloudinary is temporarily unavailable."},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        except RuntimeError:
            return Response(
                {
                    "detail": (
                        "Cloudinary is not configured."
                    )
                },
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            verified_metadata = validate_cloudinary_resource(
                cloudinary_resource,
                public_id,
            )

        except serializers.ValidationError as exc:
            return Response(
                {"detail": exc.detail},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            media, created = Media.objects.get_or_create(
                tenant=publication,
                public_id=public_id,
                defaults={
                    "uploaded_by": request.user,
                    "secure_url": verified_metadata["secure_url"],
                    "resource_type": verified_metadata["resource_type"],
                    "format": verified_metadata["format"],
                    "width": verified_metadata["width"],
                    "height": verified_metadata["height"],
                    "bytes": verified_metadata["bytes"],
                    "alt_text": alt_text,
                },
            )

        response_serializer = MediaSerializer(
            media,
            context={"request": request},
        )

        return Response(
            response_serializer.data,
            status=(
                status.HTTP_201_CREATED
                if created
                else status.HTTP_200_OK
            ),
        )


class MediaDetailView(APIView):

    permission_classes = [
        IsAuthenticated,
        HasTenantPermission,
    ]

    required_tenant_permission = "media.delete"

    def delete(self, request, pk):
        """
        Delete media belonging to the active publication.

        Cloudinary cleanup happens before deleting the database record.
        """

        publication = get_active_publication(request)

        try:
            media = Media.objects.get(
                id=pk,
                tenant=publication,
            )

        except Media.DoesNotExist:
            return Response(
                {"detail": "Media not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        public_id = media.public_id

        resource_type = media.resource_type or "image"

        try:
            get_cloudinary_config()
        except RuntimeError:
            logger.exception(
                "Cloudinary is not configured while deleting media %s.",
                public_id,
            )
            return Response(
                {"detail": "Cloudinary is not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        try:
            deletion_result = cloudinary.uploader.destroy(
                public_id,
                resource_type=resource_type,
                type="upload",
                invalidate=True,
            )

        except cloudinary.exceptions.Error:
            logger.exception(
                "Cloudinary cleanup failed for media %s.",
                public_id,
            )
            return Response(
                {
                    "detail": (
                        "The media asset could not be deleted. "
                        "Please try again."
                    )
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        if (
            not isinstance(deletion_result, dict)
            or deletion_result.get("result") not in {"ok", "not found"}
        ):
            logger.error(
                "Cloudinary returned an unexpected delete result for %s: %r",
                public_id,
                deletion_result,
            )
            return Response(
                {
                    "detail": (
                        "The media asset could not be deleted. "
                        "Please try again."
                    )
                },
                status=status.HTTP_502_BAD_GATEWAY,
            )

        with transaction.atomic():
            media.delete()

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )
