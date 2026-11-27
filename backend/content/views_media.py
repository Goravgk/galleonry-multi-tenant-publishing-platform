
import time
import uuid

from urllib.parse import urlsplit

import cloudinary
import cloudinary.api
import cloudinary.uploader
import cloudinary.utils

from django.db import transaction

from rest_framework import serializers, status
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


MAX_UPLOAD_BYTES = 5 * 1024 * 1024

ALLOWED_FORMATS = [
    "jpg",
    "jpeg",
    "png",
    "webp",
    "gif",
]

ALLOWED_RESOURCE_TYPES = [
    "image",
]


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
    Retrieve and validate Cloudinary configuration.
    """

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

    try:
        parsed = urlsplit(url)

        return (
            parsed.scheme == "https"
            and parsed.hostname == "res.cloudinary.com"
            and parsed.username is None
            and parsed.password is None
            and parsed.port is None
        )

    except ValueError:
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

    image_format = resource.get(
        "format",
        "",
    ).lower()

    if image_format not in ALLOWED_FORMATS:
        raise serializers.ValidationError(
            "Unsupported image format."
        )

    return {
        "secure_url": secure_url,
        "resource_type": "image",
        "format": image_format,
        "width": resource.get("width"),
        "height": resource.get("height"),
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
            "overwrite": False,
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
            .order_by("-created_at")
        )

        serializer = MediaSerializer(
            media,
            many=True,
            context={"request": request},
        )

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )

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

        except cloudinary.exceptions.Error:
            return Response(
                {
                    "detail": (
                        "Cloudinary asset could not be verified."
                    )
                },
                status=status.HTTP_400_BAD_REQUEST,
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

        try:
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

        except Exception:
            raise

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

        PostgreSQL deletion happens before Cloudinary cleanup.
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

        resource_type = (
            media.resource_type or "image"
        )

        media.delete()

        try:
            get_cloudinary_config()

            cloudinary.uploader.destroy(
                public_id,
                resource_type=resource_type,
                type="upload",
                invalidate=True,
            )

        except Exception:
            pass

        return Response(
            status=status.HTTP_204_NO_CONTENT,
        )
