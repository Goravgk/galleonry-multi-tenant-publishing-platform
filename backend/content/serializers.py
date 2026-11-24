
from django.db import IntegrityError, transaction
from django.utils.text import slugify

from rest_framework import serializers

from content.models import Category, Tag
from tenants.context import get_current_tenant_id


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

        # Updates: preserve the existing slug unless
        # a non-empty slug is explicitly supplied.
        if self.instance is not None:
            if not attrs.get("slug"):
                attrs.pop("slug", None)

            return attrs

        # Creation: generate slug when omitted or blank.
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
