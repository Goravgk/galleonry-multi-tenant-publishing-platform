import hashlib
import hmac
import secrets
import uuid

import nh3
from django.conf import settings
from django.db import IntegrityError, models, transaction
from django.utils import timezone
from django.utils.text import slugify

from tenants.context import get_current_tenant_id
from tenants.models import TenantAwareModel


ALLOWED_HTML_TAGS = {
    "p",
    "br",
    "strong",
    "b",
    "em",
    "i",
    "u",
    "s",
    "strike",
    "code",
    "pre",
    "blockquote",
    "h1",
    "h2",
    "h3",
    "h4",
    "ul",
    "ol",
    "li",
    "a",
    "img",
    "hr",
}

# Do NOT include "class" here; nh3 raises ValueError if "class" is in both
# `attributes` and `allowed_classes`.
ALLOWED_HTML_ATTRIBUTES = {
    "a": {"href", "title", "target"},
    "img": {"src", "alt", "title", "width", "height"},
}

ALLOWED_CODE_LANGUAGES = {
    "language-python",
    "language-javascript",
    "language-typescript",
    "language-bash",
    "language-json",
    "language-sql",
    "language-html",
    "language-css",
}

ALLOWED_HTML_CLASSES = {
    "pre": ALLOWED_CODE_LANGUAGES,
    "code": ALLOWED_CODE_LANGUAGES,
}


def _filter_html_attribute(tag: str, attr: str, value: str) -> str | None:
    """Only allow target='_blank' on links to prevent named-window hijacking."""
    if tag == "a" and attr == "target":
        return "_blank" if value == "_blank" else None
    return value


def sanitize_post_html(raw_html: str) -> str:
    """Sanitize Tiptap HTML output via nh3 to neutralize XSS and UI-overlay attacks."""
    if not raw_html:
        return ""
    return nh3.clean(
        raw_html,
        tags=ALLOWED_HTML_TAGS,
        attributes=ALLOWED_HTML_ATTRIBUTES,
        attribute_filter=_filter_html_attribute,
        allowed_classes=ALLOWED_HTML_CLASSES,
        url_schemes={"http", "https", "mailto"},
        link_rel="noopener noreferrer nofollow",
    )


def generate_tenant_unique_slug(
    instance: models.Model,
    source_value: str,
    fallback: str,
    max_length: int,
    random_suffix: bool = False,
) -> str:
    """
    Generate a tenant-scoped unique Unicode slug using `unscoped` so it works
    both during normal RLS requests and in unscoped seed scripts/management commands.
    """
    model_cls = type(instance)
    tenant_id = instance.tenant_id or get_current_tenant_id()

    if tenant_id is None:
        raise ValueError("Cannot generate a tenant slug without a tenant ID.")

    reserve = 12
    base_max = max(1, max_length - reserve)
    base_slug = slugify(source_value, allow_unicode=True)[:base_max] or fallback

    if random_suffix:
        return f"{base_slug}-{secrets.token_hex(4)}"

    qs = model_cls.unscoped.filter(
        tenant_id=tenant_id,
        slug__startswith=base_slug,
    )
    if instance.pk:
        qs = qs.exclude(pk=instance.pk)

    existing_slugs = set(qs.values_list("slug", flat=True))
    if base_slug not in existing_slugs:
        return base_slug

    counter = 1
    while f"{base_slug}-{counter}" in existing_slugs:
        counter += 1
    return f"{base_slug}-{counter}"


def hash_reporter_ip(ip_address: str) -> str:
    """
    Keyed HMAC-SHA256 hash of a reporter IP so IPv4 addresses cannot be
    reversed via rainbow tables while still allowing per-post rate/abuse checks.
    """
    if not ip_address:
        return ""
    return hmac.new(
        key=settings.SECRET_KEY.encode("utf-8"),
        msg=ip_address.strip().encode("utf-8"),
        digestmod=hashlib.sha256,
    ).hexdigest()


class AutoSlugTenantModel(TenantAwareModel):
    """
    Automatically generates and retries tenant-scoped slugs on concurrent
    collisions using transaction savepoints and PostgreSQL constraint diagnostics.
    """

    SLUG_SOURCE_FIELD = "name"
    SLUG_FALLBACK = "item"
    SLUG_MAX_LENGTH = 100
    SLUG_CONSTRAINT_NAME = ""
    SLUG_MAX_RETRIES = 5

    class Meta:
        abstract = True

    def _prepare_save(self, update_fields: set[str] | None) -> None:
        if update_fields is not None and hasattr(self, "updated_at"):
            update_fields.add("updated_at")

    def _is_slug_collision(self, exc: IntegrityError) -> bool:
        if not self.SLUG_CONSTRAINT_NAME:
            return False

        cause = getattr(exc, "__cause__", None)
        constraint_name = getattr(
            getattr(cause, "diag", None),
            "constraint_name",
            None,
        )
        return constraint_name == self.SLUG_CONSTRAINT_NAME

    def save(self, *args, **kwargs):
        raw_update_fields = kwargs.get("update_fields")
        update_fields = (
            set(raw_update_fields)
            if raw_update_fields is not None and not self._state.adding
            else None
        )
        if self._state.adding and raw_update_fields is not None:
            kwargs.pop("update_fields")

        self._prepare_save(update_fields)

        if self.slug:
            if update_fields is not None:
                if not update_fields:
                    return
                kwargs["update_fields"] = list(update_fields)
            return super().save(*args, **kwargs)

        original_slug = self.slug
        source = getattr(self, self.SLUG_SOURCE_FIELD, "") or self.SLUG_FALLBACK
        if update_fields is not None:
            update_fields.add("slug")
            kwargs["update_fields"] = list(update_fields)

        for attempt in range(self.SLUG_MAX_RETRIES):
            self.slug = generate_tenant_unique_slug(
                self,
                source_value=source,
                fallback=self.SLUG_FALLBACK,
                max_length=self.SLUG_MAX_LENGTH,
                random_suffix=(attempt > 0),
            )
            try:
                with transaction.atomic():
                    return super().save(*args, **kwargs)
            except IntegrityError as exc:
                if (
                    not self._is_slug_collision(exc)
                    or attempt == self.SLUG_MAX_RETRIES - 1
                ):
                    self.slug = original_slug
                    raise

        self.slug = original_slug
        raise RuntimeError("Unable to generate a unique tenant slug.")
class Category(AutoSlugTenantModel):
    SLUG_SOURCE_FIELD = "name"
    SLUG_FALLBACK = "category"
    SLUG_MAX_LENGTH = 100
    SLUG_CONSTRAINT_NAME = "uq_category_tenant_slug"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=80)
    slug = models.SlugField(max_length=100, allow_unicode=True)
    description = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "content_category"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "id"],
                name="uq_category_tenant_id",
            ),
            models.UniqueConstraint(
                fields=["tenant", "slug"],
                name="uq_category_tenant_slug",
            ),
            models.UniqueConstraint(
                fields=["tenant", "name"],
                name="uq_category_tenant_name",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Tag(AutoSlugTenantModel):
    SLUG_SOURCE_FIELD = "name"
    SLUG_FALLBACK = "tag"
    SLUG_MAX_LENGTH = 80
    SLUG_CONSTRAINT_NAME = "uq_tag_tenant_slug"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=60)
    slug = models.SlugField(max_length=80, allow_unicode=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "content_tag"
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "id"],
                name="uq_tag_tenant_id",
            ),
            models.UniqueConstraint(
                fields=["tenant", "slug"],
                name="uq_tag_tenant_slug",
            ),
            models.UniqueConstraint(
                fields=["tenant", "name"],
                name="uq_tag_tenant_name",
            ),
        ]

    def __str__(self) -> str:
        return self.name


class Media(TenantAwareModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_media",
    )
    public_id = models.CharField(max_length=255)
    secure_url = models.URLField(max_length=500)
    resource_type = models.CharField(max_length=32, default="image")
    format = models.CharField(max_length=20, blank=True, default="")
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    bytes = models.PositiveIntegerField(null=True, blank=True)
    alt_text = models.CharField(max_length=255, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "content_media"
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "public_id"],
                name="uq_media_tenant_public_id",
            ),
        ]

    def __str__(self) -> str:
        return self.public_id
class Post(AutoSlugTenantModel):
    SLUG_SOURCE_FIELD = "title"
    SLUG_FALLBACK = "post"
    SLUG_MAX_LENGTH = 240
    SLUG_CONSTRAINT_NAME = "uq_post_tenant_slug"

    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"
        ARCHIVED = "archived", "Archived"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    tags = models.ManyToManyField(
        Tag,
        through="PostTag",
        blank=True,
        related_name="posts",
    )
    title = models.CharField(max_length=220)
    slug = models.SlugField(max_length=240, allow_unicode=True)
    excerpt = models.TextField(blank=True, default="")
    cover_image_url = models.URLField(max_length=500, blank=True, default="")
    content_json = models.JSONField(default=dict, blank=True)
    content_html = models.TextField(blank=True, default="")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    published_at = models.DateTimeField(null=True, blank=True)
    seo_title = models.CharField(max_length=70, blank=True, default="")
    seo_description = models.CharField(max_length=160, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = "content_post"
        ordering = [models.F("published_at").desc(nulls_last=True), "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "id"],
                name="uq_post_tenant_id",
            ),
            models.UniqueConstraint(
                fields=["tenant", "slug"],
                name="uq_post_tenant_slug",
            ),
        ]
        indexes = [
            models.Index(
                fields=["tenant", "status", "-published_at"],
                name="idx_post_tenant_pub_feed",
            ),
        ]


    def _prepare_save(self, update_fields: set[str] | None) -> None:
        super()._prepare_save(update_fields)

        if update_fields is None or "content_html" in update_fields:
            self.content_html = sanitize_post_html(self.content_html)

        if self.status == self.Status.PUBLISHED and self.published_at is None:
            self.published_at = timezone.now()
            if update_fields is not None:
                update_fields.add("published_at")

    def set_tags(self, tag_list) -> None:
        if not self.pk:
            raise ValueError("Save the post before assigning tags.")

        tenant_id = self.tenant_id or get_current_tenant_id()
        if tenant_id is None:
            raise ValueError("Tenant context is required.")

        tags = list(tag_list or [])
        tag_ids = [tag.pk for tag in tags]

        if len(tag_ids) != len(set(tag_ids)):
            raise ValueError("Duplicate tags are not allowed.")

        for tag in tags:
            if str(tag.tenant_id) != str(tenant_id):
                raise ValueError("Cannot attach a tag belonging to another tenant.")

        with transaction.atomic():
            PostTag.objects.filter(
                post=self,
                tenant_id=tenant_id,
            ).delete()

            if tags:
                PostTag.objects.bulk_create(
                    [
                        PostTag(
                            tenant_id=tenant_id,
                            post=self,
                            tag=tag,
                        )
                        for tag in tags
                    ]
                )

    def __str__(self) -> str:
        return self.title


class PostTag(TenantAwareModel):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="post_tags",
    )
    tag = models.ForeignKey(
        Tag,
        on_delete=models.CASCADE,
        related_name="post_tags",
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "content_post_tag"
        constraints = [
            models.UniqueConstraint(
                fields=["tenant", "post", "tag"],
                name="uq_post_tag_tenant",
            ),
        ]


class Report(TenantAwareModel):
    class Reason(models.TextChoices):
        SPAM = "spam", "Spam or Misleading"
        HARASSMENT = "harassment", "Harassment or Hate Speech"
        COPYRIGHT = "copyright", "Copyright Infringement"
        OTHER = "other", "Other"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        REVIEWED = "reviewed", "Reviewed"
        DISMISSED = "dismissed", "Dismissed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="reports",
    )
    reason = models.CharField(
        max_length=24,
        choices=Reason.choices,
        default=Reason.OTHER,
    )
    details = models.TextField(blank=True, default="")
    reporter_ip_hash = models.CharField(max_length=64, blank=True, default="")
    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.OPEN,
    )
    reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="reviewed_reports",
    )
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "content_report"
        ordering = ["-created_at"]
        indexes = [
            models.Index(
                fields=["tenant", "status", "-created_at"],
                name="idx_report_tenant_status",
            ),
            models.Index(
                fields=["tenant", "post"],
                name="idx_report_tenant_post",
            ),
        ]

    def set_reporter_ip(self, raw_ip: str) -> None:
        self.reporter_ip_hash = hash_reporter_ip(raw_ip)

    def __str__(self) -> str:
        return f"Report({self.post_id}, {self.reason})"
