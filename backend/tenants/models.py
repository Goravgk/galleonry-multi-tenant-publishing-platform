import uuid
from uuid import UUID

from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.utils.text import slugify

from .context import get_current_tenant_id
from .exceptions import (
    NoActiveTenantError,
    TenantMismatchError,
)
from .managers import TenantAwareManager


def default_theme_config() -> dict:
    return {
        "primary_color": "#0f172a",
        "accent_color": "#2563eb",
        "background_color": "#ffffff",
        "text_color": "#1e293b",
        "heading_font": "Inter",
        "body_font": "Inter",
        "surface_tone": "pure-white",
        "font_pairing": "editorial-serif",
        "header_style": "centered",
    }


def _to_uuid(value: UUID | str | None) -> UUID | None:
    if value is None:
        return None
    return value if isinstance(value, UUID) else UUID(str(value))


def _is_slug_unique_violation(exc: IntegrityError) -> bool:
    cause = getattr(exc, "__cause__", None)
    pgcode = getattr(cause, "pgcode", None)
    if pgcode is not None:
        return pgcode == "23505" and "slug" in str(exc).lower()
    return "unique" in str(exc).lower() and "slug" in str(exc).lower()


class Publication(models.Model):
    id = models.UUIDField(
        primary_key=True,
        default=uuid.uuid4,
        editable=False,
    )
    name = models.CharField(max_length=120)
    slug = models.SlugField(
        max_length=140,
        unique=True,
    )
    description = models.TextField(
        blank=True,
        default="",
    )
    logo_url = models.URLField(
        blank=True,
        default="",
    )
    theme_config = models.JSONField(
        default=default_theme_config,
        blank=True,
    )
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="owned_publications",
    )
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "tenants_publication"
        ordering = ["-created_at"]

    def _generate_unique_slug(self, base_slug: str) -> str:
        existing_slugs = set(
            Publication.objects.filter(slug__startswith=base_slug)
            .exclude(pk=self.pk)
            .values_list("slug", flat=True)
        )
        if base_slug not in existing_slugs:
            return base_slug

        counter = 1
        while f"{base_slug}-{counter}" in existing_slugs:
            counter += 1
        return f"{base_slug}-{counter}"

    def save(self, *args, **kwargs):
        if self.slug:
            super().save(*args, **kwargs)
            return

        base_slug = slugify(self.name)[:125] or "publication"

        for attempt in range(3):
            self.slug = self._generate_unique_slug(base_slug)
            try:
                with transaction.atomic():
                    super().save(*args, **kwargs)
                return
            except IntegrityError as exc:
                self.slug = ""
                if not _is_slug_unique_violation(exc) or attempt == 2:
                    raise

    def __str__(self) -> str:
        return f"{self.name} ({self.slug})"


class TenantAwareModel(models.Model):
    """
    Abstract base model for all tenant-scoped models.
    Enforces fail-closed ORM isolation via `objects` while keeping `unscoped`
    as `_base_manager` for internal cascade deletes and system FK lookups.
    """

    tenant = models.ForeignKey(
        Publication,
        on_delete=models.CASCADE,
        related_name="+",
    )

    objects = TenantAwareManager()
    unscoped = models.Manager()

    class Meta:
        abstract = True
        default_manager_name = "objects"
        base_manager_name = "unscoped"

    def save(self, *args, **kwargs):
        current_tenant_id = _to_uuid(get_current_tenant_id())

        if current_tenant_id is None:
            raise NoActiveTenantError(
                "Cannot save tenant-aware objects "
                "without an active tenant context."
            )

        obj_tenant_id = _to_uuid(self.tenant_id)

        if self._state.adding:
            if obj_tenant_id is None:
                self.tenant_id = current_tenant_id
            elif obj_tenant_id != current_tenant_id:
                raise TenantMismatchError(
                    "Cannot create an object for another tenant."
                )
        elif obj_tenant_id != current_tenant_id:
            raise TenantMismatchError(
                "Cannot modify an object belonging to another tenant."
            )

        super().save(*args, **kwargs)
