
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from rest_framework import serializers
from urllib.parse import urlsplit


from content.models import Category, Tag, Post, Media
from tenants.context import get_current_tenant_id

from django.contrib.auth import get_user_model
from django.utils import timezone

from rest_framework.exceptions import PermissionDenied

from accounts.permissions import ROLE_PERMISSIONS, get_user_role
from content.sanitizers import sanitize_post_html


User = get_user_model()

SLUG_MAX_LENGTH = 120


class TenantScopedTaxonomyValidationMixin:
    """
    Shared tenant-scoped validation for Category and Tag.

    Features:
    - Case-insensitive name uniqueness.
    - Normalized slug uniqueness.
    - Automatic slug generation on creation.
    - Existing slug preservation during updates.
    - Missing tenant context validation.
    - Database uniqueness violation handling.
    """

    unique_constraints = {
        "unique_category_name_per_tenant": "name",
        "unique_category_slug_per_tenant": "slug",
        "unique_tag_name_per_tenant": "name",
        "unique_tag_slug_per_tenant": "slug",
    }

    def get_tenant_id(self):
        tenant_id = get_current_tenant_id()

        if tenant_id is None:
            raise serializers.ValidationError(
                "Tenant context is missing."
            )

        return tenant_id

    def validate_name(self, value):
        value = value.strip()

        if not value:
            raise serializers.ValidationError(
                "Name cannot be blank."
            )

        tenant_id = self.get_tenant_id()

        queryset = self.Meta.model.objects.filter(
            tenant_id=tenant_id,
            name__iexact=value,
        )

        if self.instance is not None:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():
            raise serializers.ValidationError(
                f"A {self.Meta.model.__name__.lower()} "
                "with this name already exists in this publication."
            )

        return value

    def validate_slug(self, value):
        if not value:
            return value

        normalized_slug = slugify(value.strip())

        if not normalized_slug:
            raise serializers.ValidationError(
                "Slug must contain valid URL characters."
            )

        if len(normalized_slug) > SLUG_MAX_LENGTH:
            raise serializers.ValidationError(
                f"Slug cannot exceed {SLUG_MAX_LENGTH} characters."
            )

        tenant_id = self.get_tenant_id()

        queryset = self.Meta.model.objects.filter(
            tenant_id=tenant_id,
            slug=normalized_slug,
        )

        if self.instance is not None:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():
            raise serializers.ValidationError(
                f"A {self.Meta.model.__name__.lower()} "
                "with this slug already exists in this publication."
            )

        return normalized_slug

    def validate(self, attrs):
        attrs = super().validate(attrs)

        tenant_id = self.get_tenant_id()

        if self.instance is not None:
            if not attrs.get("slug"):
                attrs.pop("slug", None)

            return attrs

        if not attrs.get("slug"):
            name = attrs.get("name")

            if not name:
                raise serializers.ValidationError({
                    "name": "Name is required to generate a slug."
                })

            generated_slug = slugify(name)

            if not generated_slug:
                raise serializers.ValidationError({
                    "slug": (
                        "Unable to generate a valid slug from this name."
                    )
                })

            if len(generated_slug) > SLUG_MAX_LENGTH:
                raise serializers.ValidationError({
                    "slug": (
                        f"Generated slug cannot exceed "
                        f"{SLUG_MAX_LENGTH} characters."
                    )
                })

            queryset = self.Meta.model.objects.filter(
                tenant_id=tenant_id,
                slug=generated_slug,
            )

            if queryset.exists():
                raise serializers.ValidationError({
                    "slug": (
                        f"Auto-generated slug '{generated_slug}' "
                        "already exists in this publication."
                    )
                })

            attrs["slug"] = generated_slug

        return attrs

    def _handle_integrity_error(self, exc):
        """
        Convert recognized PostgreSQL uniqueness violations
        into DRF validation errors.

        Unknown IntegrityErrors are re-raised.
        """
        cause = exc.__cause__
        diagnostic = getattr(cause, "diag", None)

        constraint_name = getattr(
            diagnostic,
            "constraint_name",
            None,
        )

        field_name = self.unique_constraints.get(
            constraint_name
        )

        if field_name:
            raise serializers.ValidationError({
                field_name: (
                    f"A {self.Meta.model.__name__.lower()} "
                    f"with this {field_name} already exists "
                    "in this publication."
                )
            }) from exc

        raise exc

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return super().create(validated_data)

        except IntegrityError as exc:
            self._handle_integrity_error(exc)

    def update(self, instance, validated_data):
        try:
            with transaction.atomic():
                return super().update(
                    instance,
                    validated_data,
                )

        except IntegrityError as exc:
            self._handle_integrity_error(exc)


class CategorySerializer(
    TenantScopedTaxonomyValidationMixin,
    serializers.ModelSerializer,
):
    slug = serializers.SlugField(
        required=False,
        allow_blank=True,
        max_length=SLUG_MAX_LENGTH,
    )

    class Meta:
        model = Category

        fields = [
            "id",
            "name",
            "slug",
            "description",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
            "updated_at",
        ]


class TagSerializer(
    TenantScopedTaxonomyValidationMixin,
    serializers.ModelSerializer,
):
    slug = serializers.SlugField(
        required=False,
        allow_blank=True,
        max_length=SLUG_MAX_LENGTH,
    )

    class Meta:
        model = Tag

        fields = [
            "id",
            "name",
            "slug",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "created_at",
        ]


class PostAuthorSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["id", "email", "full_name"]
        read_only_fields = fields


class PostCategorySummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug"]
        read_only_fields = fields


class PostTagSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ["id", "name", "slug"]
        read_only_fields = fields


class PostSerializer(serializers.ModelSerializer):
    author = PostAuthorSummarySerializer(read_only=True)
    author_email = serializers.EmailField(
        source="author.email",
        read_only=True,
    )

    category = PostCategorySummarySerializer(read_only=True)
    category_id = serializers.UUIDField(
        required=False,
        allow_null=True,
        write_only=True,
    )

    tags = PostTagSummarySerializer(
        many=True,
        read_only=True,
    )
    tag_ids = serializers.ListField(
        child=serializers.UUIDField(),
        required=False,
        write_only=True,
    )

    slug = serializers.SlugField(
        required=False,
        allow_blank=True,
        max_length=240,
    )

    content_json = serializers.JSONField(
        required=False,
        default=dict,
    )

    content_html = serializers.CharField(
        required=False,
        allow_blank=True,
        default="",
    )

    class Meta:
        model = Post

        fields = [
            "id",
            "author",
            "author_email",
            "category",
            "category_id",
            "tags",
            "tag_ids",
            "title",
            "slug",
            "excerpt",
            "cover_image_url",
            "content_json",
            "content_html",
            "status",
            "published_at",
            "seo_title",
            "seo_description",
            "created_at",
            "updated_at",
        ]

        read_only_fields = [
            "id",
            "author",
            "author_email",
            "category",
            "tags",
            "created_at",
            "updated_at",
        ]


    def _get_tenant_id(self):
        request = self.context["request"]

        tenant_id = getattr(request, "tenant_id", None)

        if tenant_id is None:
            publication = getattr(request, "publication", None)

            if publication is not None:
                tenant_id = publication.id

        if tenant_id is None:
            raise serializers.ValidationError(
                "Tenant context is missing."
            )

        return tenant_id


    def validate_content_json(self, value):
        if value is None:
            return {}

        if not isinstance(value, dict):
            raise serializers.ValidationError(
                "content_json must be a JSON object."
            )

        return value

    def validate_content_html(self, value):
        return sanitize_post_html(value or "")


    def validate_category_id(self, value):
        if value is None:
            return None

        tenant_id = self._get_tenant_id()

        category = Category.objects.filter(
            id=value,
            tenant_id=tenant_id,
        ).first()

        if category is None:
            raise serializers.ValidationError(
                "Category does not exist in this publication."
            )

        return category



    def validate_tag_ids(self, value):
        if not value:
            return []

        tenant_id = self._get_tenant_id()

        unique_ids = list(dict.fromkeys(value))

        tags = list(
            Tag.objects.filter(
                id__in=unique_ids,
                tenant_id=tenant_id,
            )
        )

        if len(tags) != len(unique_ids):
            raise serializers.ValidationError(
                "One or more tags do not belong to this publication."
            )

        tag_map = {
            tag.id: tag
            for tag in tags
        }

        return [
            tag_map[tag_id]
            for tag_id in unique_ids
        ]

    def validate_slug(self, value):
        if not value:
            return ""

        tenant_id = self._get_tenant_id()

        queryset = Post.objects.filter(
            tenant_id=tenant_id,
            slug=value,
        )

        if self.instance is not None:
            queryset = queryset.exclude(
                pk=self.instance.pk
            )

        if queryset.exists():
            raise serializers.ValidationError(
                "A post with this slug already exists "
                "in this publication."
            )

        return value



    def validate(self, attrs):
        attrs = super().validate(attrs)

        request = self.context["request"]

        tenant_id = self._get_tenant_id()

        role = get_user_role(
            request.user,
            tenant_id,
        )

        allowed_perms = ROLE_PERMISSIONS.get(
            role,
            set(),
        )

        can_publish = "post.publish" in allowed_perms

        target_status = attrs.get(
            "status",
            self.instance.status
            if self.instance
            else Post.Status.DRAFT,
        )

        published_at_in_payload = "published_at" in attrs

        if not can_publish:

            if target_status != Post.Status.DRAFT:
                raise PermissionDenied(
                    "Authors can only save drafts. "
                    "Ask an Editor or Owner to publish."
                )

            if (
                published_at_in_payload
                and attrs["published_at"] is not None
            ):
                raise PermissionDenied(
                    "Authors cannot schedule or set "
                    "a publish timestamp."
                )

        if self.instance is not None and not attrs.get("slug"):
            attrs.pop("slug", None)

        if target_status == Post.Status.PUBLISHED:

            effective_published_at = attrs.get(
                "published_at",
                self.instance.published_at
                if self.instance
                else None,
            )

            if effective_published_at is None:
                attrs["published_at"] = timezone.now()

        elif target_status == Post.Status.DRAFT:
            attrs["published_at"] = None

        return attrs



    def create(self, validated_data):
        category = validated_data.pop(
            "category_id",
            None,
        )

        tags = validated_data.pop(
            "tag_ids",
            None,
        )

        if category is not None:
            validated_data["category"] = category

        post = Post.objects.create(
            **validated_data
        )

        if tags is not None:
            post.set_tags(tags)

        return post



    def update(self, instance, validated_data):

        has_category = "category_id" in validated_data

        category = validated_data.pop(
            "category_id",
            None,
        )

        has_tags = "tag_ids" in validated_data

        tags = validated_data.pop(
            "tag_ids",
            None,
        )

        if has_category:
            instance.category = category

        for attr, value in validated_data.items():
            setattr(instance, attr, value)

        instance.save()

        if has_tags:
            instance.set_tags(tags or [])

        return instance

class CloudinarySignSerializer(serializers.Serializer):
    """
    Validates optional Cloudinary upload parameters.

    The backend generates the signature.
    Clients cannot choose arbitrary resource types.
    """

    resource_type = serializers.ChoiceField(
        choices=["image"],
        default="image",
        required=False,
    )
    folder_suffix = serializers.ChoiceField(
        choices=["posts", "branding"],
        default="posts",
        required=False,
    )

class MediaSerializer(serializers.ModelSerializer):
    uploaded_by_email = serializers.EmailField(
        source="uploaded_by.email",
        read_only=True,
    )

    class Meta:
        model = Media
        fields = [
            "id",
            "public_id",
            "secure_url",
            "resource_type",
            "alt_text",
            "width",
            "height",
            "bytes",
            "format",
            "uploaded_by_email",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "public_id",
            "secure_url",
            "resource_type",
            "width",
            "height",
            "bytes",
            "format",
            "uploaded_by_email",
            "created_at",
        ]


    def validate_url(self, value):
        parsed = urlsplit(value)

        if (
            parsed.scheme != "https"
            or parsed.hostname != "res.cloudinary.com"
            or parsed.username is not None
            or parsed.password is not None
            or parsed.port is not None
        ):
            raise serializers.ValidationError(
                "Media URL must be a valid HTTPS Cloudinary delivery URL."
            )

        return value

    def validate_public_id(self, value):
        request = self.context.get("request")

        publication = getattr(
            request,
            "publication",
            None,
        ) if request else None

        if publication is None:
            raise serializers.ValidationError(
                "Active publication context is required."
            )

        expected_prefix = f"publications/{publication.id}/"

        if not value.startswith(expected_prefix):
            raise serializers.ValidationError(
                "Asset public_id must reside inside the active publication folder."
            )

        return value