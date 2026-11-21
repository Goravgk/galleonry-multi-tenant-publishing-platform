import re

from django.utils.text import slugify
from rest_framework import serializers

from accounts.models import Membership
from .models import Publication, default_theme_config

HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})$")
FONT_NAME_RE = re.compile(r"^[a-zA-Z0-9\s\-_]+$")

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

            cleaned[key] = trimmed

        existing = (
            self.instance.theme_config
            if self.instance and self.partial and isinstance(self.instance.theme_config, dict)
            else {}
        )
        return {**defaults, **existing, **cleaned}
