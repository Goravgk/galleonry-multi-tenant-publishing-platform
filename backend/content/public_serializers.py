
"""
Public Reader API serializers.

Provides read-only serializers for unauthenticated public endpoints.

Security:
- Explicit public field allowlists.
- No author email exposure.
- No internal moderation metadata.
- No writable tenant or post associations.
- Public serializers are read-only except report creation.
- content_html must be sanitized with nh3 before storage.
"""

from __future__ import annotations

from django.contrib.auth import get_user_model
from rest_framework import serializers

from content.models import Category, Post, Report, Tag
from content.sanitizers import sanitize_post_html
from tenants.models import Publication


User = get_user_model()



class PublicPublicationSerializer(serializers.ModelSerializer):
    """
    Public publication profile, branding, and theme configuration.
    """

    class Meta:
        model = Publication
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "logo_url",
            "theme_config",
            "created_at",
        )
        read_only_fields = fields



class PublicAuthorSerializer(serializers.ModelSerializer):
    """
    Minimal, privacy-safe public author metadata.

    Never exposes:
    - Email
    - Password
    - Authentication information
    - Account permissions
    - Membership information
    """

    display_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "id",
            "display_name",
        )
        read_only_fields = fields

    def get_display_name(self, obj) -> str:
        """
        Resolve a public author display name.

        Priority:
        1. full_name
        2. first_name + last_name
        3. name
        4. username
        5. Editorial Team

        Email is never used as a fallback.
        """

        full_name = getattr(obj, "full_name", None)

        if full_name:
            full_name = full_name.strip()

        if not full_name:
            full_name = (
                f"{getattr(obj, 'first_name', '')} "
                f"{getattr(obj, 'last_name', '')}"
            ).strip()

        if full_name:
            return full_name

        name = getattr(obj, "name", None)

        if name:
            return name.strip()

        username = getattr(obj, "username", None)

        if username:
            return username

        return "Editorial Team"



class PublicCategorySerializer(serializers.ModelSerializer):
    """
    Public category representation.

    post_count must be supplied through queryset annotation.
    """

    post_count = serializers.IntegerField(
        read_only=True,
        default=0,
    )

    class Meta:
        model = Category
        fields = (
            "id",
            "name",
            "slug",
            "description",
            "post_count",
        )
        read_only_fields = fields



class PublicTagSerializer(serializers.ModelSerializer):
    """
    Public tag representation.

    post_count must be supplied through queryset annotation.
    """

    post_count = serializers.IntegerField(
        read_only=True,
        default=0,
    )

    class Meta:
        model = Tag
        fields = (
            "id",
            "name",
            "slug",
            "post_count",
        )
        read_only_fields = fields



class PublicPostListSerializer(serializers.ModelSerializer):
    """
    Lightweight public post representation.

    Intended for:
    - Public feeds
    - Category archives
    - Tag archives
    - Search results

    Excludes full content_html to keep responses compact.
    """

    author = PublicAuthorSerializer(read_only=True)

    category = PublicCategorySerializer(
        read_only=True,
    )

    tags = PublicTagSerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = Post
        fields = (
            "id",
            "title",
            "slug",
            "excerpt",
            "cover_image_url",
            "published_at",
            "author",
            "category",
            "tags",
        )
        read_only_fields = fields



class PublicPostDetailSerializer(serializers.ModelSerializer):
    """
    Complete public post representation.

    Includes sanitized content_html and public SEO metadata.
    """

    author = PublicAuthorSerializer(read_only=True)

    category = PublicCategorySerializer(
        read_only=True,
    )

    tags = PublicTagSerializer(
        many=True,
        read_only=True,
    )

    content_html = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = (
            "id",
            "title",
            "slug",
            "excerpt",
            "content_html",
            "cover_image_url",
            "published_at",
            "updated_at",
            "seo_title",
            "seo_description",
            "author",
            "category",
            "tags",
        )
        read_only_fields = fields

    def get_content_html(self, obj: Post) -> str:
        return sanitize_post_html(obj.content_html)



class PublicReportCreateSerializer(serializers.ModelSerializer):
    """
    Validates unauthenticated reader abuse reports.

    Tenant, Post, and reporter_ip_hash are injected exclusively
    by the public API view.

    These associations are never accepted from request data.
    """

    reason = serializers.ChoiceField(
        choices=Report.Reason.choices,
        default=Report.Reason.OTHER,
    )

    details = serializers.CharField(
        required=False,
        allow_blank=True,
        max_length=1000,
        default="",
        trim_whitespace=True,
    )

    class Meta:
        model = Report
        fields = (
            "id",
            "reason",
            "details",
            "created_at",
        )
        read_only_fields = (
            "id",
            "created_at",
        )

    def validate_details(self, value: str) -> str:
        return value.strip()
