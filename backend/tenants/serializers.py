import re

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.utils.text import slugify
from rest_framework import serializers

from accounts.models import Membership
from .models import Publication, default_theme_config

User = get_user_model()

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
FONT_NAME_RE = re.compile(r"^[a-zA-Z0-9\s\-_]+$")
THEME_CONFIG_CHOICES = {
    "surface_tone": {
        "pure-white",
        "warm-paper",
        "stone",
    },
    "font_pairing": {
        "editorial-serif",
        "editorial-contrast",
        "clean-sans",
        "classic-mono",
    },
    "header_style": {
        "centered",
        "left-aligned",
        "minimal",
    },
}
ASSIGNABLE_MEMBER_ROLES = (
    (Membership.Role.EDITOR, Membership.Role.EDITOR.label),
    (Membership.Role.AUTHOR, Membership.Role.AUTHOR.label),
)

RESERVED_SLUGS = frozenset(
    {
        "admin",
        "api",
        "app",
        "auth",
        "billing",
        "dashboard",
        "docs",
        "help",
        "login",
        "logout",
        "media",
        "settings",
        "signup",
        "static",
        "status",
        "support",
        "www",
    }
)


class PublicationSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    logo_url = serializers.URLField(required=False, allow_blank=True, allow_null=True)

    class Meta:
        model = Publication
        fields = [
            "id",
            "name",
            "slug",
            "description",
            "logo_url",
            "theme_config",
            "role",
            "created_at",
            "updated_at",
        ]
        read_only_fields = ["id", "role", "created_at", "updated_at"]
        extra_kwargs = {
            "slug": {"required": False},
        }

    def validate_logo_url(self, value):
        return value or ""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance is not None:
            self.fields["slug"].read_only = True

    def get_role(self, obj: Publication) -> str | None:
        role_map = self.context.get("role_map")
        if role_map is not None:
            return role_map.get(obj.id)

        if hasattr(obj, "my_role"):
            return obj.my_role

        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None

        membership = (
            Membership.objects.filter(user=request.user, publication=obj)
            .only("role")
            .first()
        )
        return membership.role if membership else None

    def validate_slug(self, value: str) -> str:
        normalized = slugify(value)
        if not normalized:
            raise serializers.ValidationError(
                "Slug must contain at least one alphanumeric character."
            )

        if normalized in RESERVED_SLUGS:
            raise serializers.ValidationError(
                f"'{normalized}' is a reserved slug and cannot be used."
            )

        qs = Publication.objects.filter(slug=normalized)
        if self.instance is not None:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise serializers.ValidationError(
                "A publication with this slug already exists."
            )

        return normalized

    def validate_theme_config(self, value: dict) -> dict:
        if not isinstance(value, dict):
            raise serializers.ValidationError("theme_config must be a JSON object.")

        defaults = default_theme_config()
        unknown_keys = set(value.keys()) - set(defaults.keys())
        if unknown_keys:
            raise serializers.ValidationError(
                f"Unknown theme_config keys: {', '.join(sorted(unknown_keys))}."
            )

        cleaned: dict[str, str] = {}
        for key, val in value.items():
            if not isinstance(val, str):
                raise serializers.ValidationError(
                    f"Value for '{key}' must be a string."
                )

            trimmed = val.strip()
            if key.endswith("_color"):
                if not HEX_COLOR_RE.match(trimmed):
                    raise serializers.ValidationError(
                        f"'{key}' must be a valid hex color (e.g., #0f172a or #fff)."
                    )
            elif key.endswith("_font"):
                if not FONT_NAME_RE.match(trimmed):
                    raise serializers.ValidationError(
                        f"'{key}' contains invalid characters."
                    )
            elif (
                key in THEME_CONFIG_CHOICES
                and trimmed not in THEME_CONFIG_CHOICES[key]
            ):
                raise serializers.ValidationError(
                    f"'{key}' must be one of the supported theme options."
                )

            cleaned[key] = trimmed

        existing = (
            self.instance.theme_config
            if self.instance and self.partial and isinstance(self.instance.theme_config, dict)
            else {}
        )
        return {**defaults, **existing, **cleaned}

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return super().create(validated_data)
        except IntegrityError as exc:
            slug = validated_data.get("slug")
            if slug and Publication.objects.filter(slug=slug).exists():
                raise serializers.ValidationError({
                    "slug": "A publication with this slug already exists."
                }) from exc
            raise


class MembershipReadSerializer(serializers.ModelSerializer):
    user_id = serializers.UUIDField(read_only=True)
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(
        source="user.full_name",
        read_only=True,
    )

    class Meta:
        model = Membership
        fields = [
            "id",
            "user_id",
            "email",
            "full_name",
            "role",
            "created_at",
        ]
        read_only_fields = fields


class MembershipCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    role = serializers.ChoiceField(
        choices=ASSIGNABLE_MEMBER_ROLES,
        default=Membership.Role.AUTHOR,
    )

    def validate_email(self, value):
        return User.objects.normalize_email(value).strip().lower()


class MembershipRoleUpdateSerializer(serializers.ModelSerializer):
    role = serializers.ChoiceField(
        choices=ASSIGNABLE_MEMBER_ROLES,
    )

    class Meta:
        model = Membership
        fields = ["role"]
