
from datetime import timezone as datetime_timezone
from urllib.parse import quote
from xml.etree import ElementTree as ET
from tenants.context import reset_current_tenant_id, set_current_tenant_id


from django.conf import settings
from django.core.exceptions import FieldDoesNotExist
from django.db import connection, transaction
from django.http import Http404, HttpResponse
from django.utils import timezone
from django.utils.feedgenerator import Rss201rev2Feed, RssFeed
from django.utils.html import strip_tags
from django.views.decorators.http import require_GET

from tenants.models import Publication
from .models import Post


MAX_FEED_ITEMS = 20
MAX_SITEMAP_ITEMS = 5000

SITEMAP_NAMESPACE = (
    "http://www.sitemaps.org/schemas/sitemap/0.9"
)

ET.register_namespace("", SITEMAP_NAMESPACE)


# ---------------------------------------------------------------------
# XML and feed text safety
# ---------------------------------------------------------------------

def _clean_xml_text(value):
    """
    Remove characters forbidden by XML 1.0.
    """
    if not value:
        return ""

    return "".join(
        char
        for char in str(value)
        if (
            ord(char) in (0x09, 0x0A, 0x0D)
            or 0x20 <= ord(char) <= 0xD7FF
            or 0xE000 <= ord(char) <= 0xFFFD
            or 0x10000 <= ord(char) <= 0x10FFFF
        )
    )


def _clean_feed_text(value):
    """
    Convert feed metadata into safe, readable plain text.

    Removes HTML tags, strips XML 1.0-invalid characters first,
    and normalizes whitespace.
    """
    value = _clean_xml_text(strip_tags(value or ""))
    return " ".join(value.split())



# ---------------------------------------------------------------------
# Tenant security
# ---------------------------------------------------------------------

def _set_tenant_context(tenant_id):
    """
    Set PostgreSQL transaction-local tenant context for RLS.

    Must be called inside transaction.atomic().

    The setting automatically resets when the transaction ends.
    """
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT set_config('app.current_tenant_id', %s, true)",
            [str(tenant_id)],
        )


def _get_publication(publication_slug):
    """
    Retrieve a publication.

    If Publication has an is_active field, inactive publications
    are excluded.

    Assumes Publication is not restricted by tenant RLS.
    """
    queryset = Publication.objects.filter(
        slug=publication_slug,
    )

    try:
        Publication._meta.get_field("is_active")
    except FieldDoesNotExist:
        pass
    else:
        queryset = queryset.filter(is_active=True)

    publication = queryset.first()

    if publication is None:
        raise Http404("Publication not found.")

    return publication


# ---------------------------------------------------------------------
# Frontend URL helpers
# ---------------------------------------------------------------------

def _get_frontend_base_url():
    """
    Return the configured frontend URL.

    Canonical article and sitemap URLs must point to the frontend,
    not the Django backend.
    """
    frontend_url = getattr(settings, "FRONTEND_URL", None)

    if not frontend_url:
        raise RuntimeError(
            "FRONTEND_URL must be configured in Django settings."
        )

    return frontend_url.rstrip("/")


def _get_blog_url(publication):
    """
    Construct the publication blog homepage URL.
    """
    return (
        f"{_get_frontend_base_url()}/blog/"
        f"{quote(publication.slug, safe='')}"
    )


def _get_post_url(publication, post):
    """
    Construct the canonical public article URL.
    """
    return (
        f"{_get_blog_url(publication)}/"
        f"{quote(post.slug, safe='')}"
    )


# ---------------------------------------------------------------------
# RSS helpers
# ---------------------------------------------------------------------

def _get_post_description(post):
    """
    Return readable plain-text RSS descriptions.

    Strip HTML from excerpts and article content.
    """
    excerpt = _clean_feed_text(post.excerpt)

    if excerpt:
        return excerpt

    content = _clean_feed_text(post.content_html)

    if len(content) > 240:
        return content[:240].rstrip() + "..."

    return content


def _get_author_name(post):
    """
    Return a safe author display name.

    Supports custom user models without get_full_name().
    """
    author = post.author

    if not author:
        return None

    get_full_name = getattr(author, "get_full_name", None)

    if callable(get_full_name):
        full_name = _clean_feed_text(get_full_name())

        if full_name:
            return full_name

    email = getattr(author, "email", None)

    return _clean_feed_text(email) if email else None


def _get_post_categories(post):
    """
    Return the article category for RSS readers.
    """
    if post.category:
        return [_clean_feed_text(post.category.name)]

    return []


def _get_post_title(post):
    """
    Return SEO title when available, otherwise article title.
    """
    return _clean_feed_text(
        getattr(post, "seo_title", None) or post.title
    )


# ---------------------------------------------------------------------
# Extended RSS generator
# ---------------------------------------------------------------------

class ExtendedRssFeed(Rss201rev2Feed):
    """
    RSS 2.0 feed with Atom self-link and content:encoded support.

    Uses Django's public XML handler instead of private _write()
    or manually generated CDATA sections.
    """

    def root_attributes(self):
        attrs = super().root_attributes()

        attrs["xmlns:content"] = (
            "http://purl.org/rss/1.0/modules/content/"
        )

        attrs["xmlns:atom"] = (
            "http://www.w3.org/2005/Atom"
        )

        return attrs

    def add_root_elements(self, handler):
        feed_url = self.feed.get("feed_url")
        self.feed["feed_url"] = None
        try:
            super().add_root_elements(handler)
        finally:
            self.feed["feed_url"] = feed_url

        if feed_url:
            handler.addQuickElement(
                "atom:link",
                "",
                {
                    "href": feed_url,
                    "rel": "self",
                    "type": "application/rss+xml",
                },
            )






    def add_item_elements(self, handler, item):
        super().add_item_elements(handler, item)

        content = item.get("content_encoded")

        if content:
            content = _clean_xml_text(content)

            handler.startElement("content:encoded", {})

            # XML-escape article HTML safely.
            # RSS parsers recover the original HTML text.
            handler.characters(content)

            handler.endElement("content:encoded")


# ---------------------------------------------------------------------
# RSS endpoint
# ---------------------------------------------------------------------
@require_GET
def publication_rss_feed(request, publication_slug):
    """
    Public RSS 2.0 feed.

    Route:
        /api/public/<publication_slug>/rss/

    Security:
        - No reader authentication required.
        - Only active publications are accessible when supported.
        - Tenant RLS context is established before Post queries.
        - Only published and due posts are returned.
        - Tenant filtering is explicit.
        - Database access occurs inside transaction.atomic().
    """

    publication = _get_publication(publication_slug)

    now = timezone.now()

    # Retrieve tenant-protected posts.
    token = set_current_tenant_id(publication.id)
    try:
        with transaction.atomic():
            _set_tenant_context(publication.id)

            posts = list(
                Post.objects.filter(
                    tenant_id=publication.id,
                    status=Post.Status.PUBLISHED,
                    published_at__isnull=False,
                    published_at__lte=now,
                )
                .select_related(
                    "author",
                    "category",
                )
                .order_by(
                    "-published_at",
                    "-created_at",
                )[:MAX_FEED_ITEMS]
            )
    finally:
        reset_current_tenant_id(token)

    # Frontend canonical URLs.
    blog_url = _get_blog_url(publication)

    # Backend RSS self-link.
    feed_url = request.build_absolute_uri(request.path)

    # Sanitize publication metadata.
    publication_name = _clean_feed_text(publication.name)

    publication_description = _clean_feed_text(
        publication.description
        or f"Latest articles from {publication.name}."
    )

    feed = ExtendedRssFeed(
        title=publication_name,
        link=blog_url,
        description=publication_description,
        language="en",
        feed_url=feed_url,
        author_name=publication_name,
    )

    # Add RSS articles.
    for post in posts:
        post_url = _get_post_url(
            publication,
            post,
        )

        feed.add_item(
            title=_get_post_title(post),
            link=post_url,
            description=_get_post_description(post),

            # Correct Django RSS GUID arguments.
            unique_id=post_url,
            unique_id_is_permalink=True,

            pubdate=post.published_at,
            updateddate=post.updated_at,
            author_name=_get_author_name(post),
            categories=_get_post_categories(post),

            # Full article HTML.
            # Must be sanitized before storage using nh3.
            content_encoded=post.content_html or "",
        )

    response = HttpResponse(
        content_type="application/rss+xml; charset=utf-8"
    )

    feed.write(response, "utf-8")

    response["Cache-Control"] = "public, max-age=300"

    return response


# ---------------------------------------------------------------------
# Sitemap helpers
# ---------------------------------------------------------------------

def _sitemap_element(parent, name, value):
    """
    Create an XML sitemap element.

    ElementTree automatically escapes XML special characters.
    """
    element = ET.SubElement(
        parent,
        f"{{{SITEMAP_NAMESPACE}}}{name}",
    )

    element.text = _clean_xml_text(value)

    return element

def _format_lastmod(post):
    """
    Format the last modification datetime as UTC.
    """
    lastmod = post.updated_at or post.published_at

    if lastmod is None:
        lastmod = timezone.now()

    return (
        lastmod
        .astimezone(datetime_timezone.utc)
        .strftime("%Y-%m-%dT%H:%M:%SZ")
    )


# ---------------------------------------------------------------------
# Sitemap endpoint
# ---------------------------------------------------------------------

@require_GET
def publication_sitemap(request, publication_slug):
    """
    XML sitemap for a publication and its published posts.

    Route:
        /api/public/<publication_slug>/sitemap.xml

    Includes:
        - Publication blog homepage.
        - Published articles.
        - Last modification timestamps.
        - XML-safe URLs.

    MVP limits:
        - Maximum 5,000 article URLs.
        - Avoids PostgreSQL server-side cursors.
    """

    publication = _get_publication(publication_slug)

    blog_url = _get_blog_url(publication)

    root = ET.Element(
        f"{{{SITEMAP_NAMESPACE}}}urlset"
    )

    # Publication homepage.
    homepage = ET.SubElement(
        root,
        f"{{{SITEMAP_NAMESPACE}}}url",
    )

    _sitemap_element(
        homepage,
        "loc",
        blog_url,
    )

    _sitemap_element(
        homepage,
        "changefreq",
        "daily",
    )

    _sitemap_element(
        homepage,
        "priority",
        "0.8",
    )

    # Retrieve tenant-protected articles.
    now = timezone.now()

    token = set_current_tenant_id(publication.id)
    try:
        with transaction.atomic():
            _set_tenant_context(publication.id)

            posts = list(
                Post.objects.filter(
                    tenant_id=publication.id,
                    status=Post.Status.PUBLISHED,
                    published_at__isnull=False,
                    published_at__lte=now,
                )
                .only(
                    "slug",
                    "updated_at",
                    "published_at",
                )
                .order_by("-published_at")[
                    :MAX_SITEMAP_ITEMS
                ]
            )
    finally:
        reset_current_tenant_id(token)

    # Add article URLs.
    for post in posts:
        post_url = (
            f"{blog_url}/"
            f"{quote(post.slug, safe='')}"
        )

        url_element = ET.SubElement(
            root,
            f"{{{SITEMAP_NAMESPACE}}}url",
        )

        _sitemap_element(
            url_element,
            "loc",
            post_url,
        )

        _sitemap_element(
            url_element,
            "lastmod",
            _format_lastmod(post),
        )

        _sitemap_element(
            url_element,
            "changefreq",
            "weekly",
        )

        _sitemap_element(
            url_element,
            "priority",
            "0.7",
        )

    # Generate XML response.
    xml_body = ET.tostring(
        root,
        encoding="utf-8",
        xml_declaration=True,
    )

    response = HttpResponse(
        xml_body,
        content_type="application/xml; charset=utf-8",
    )

    response["Cache-Control"] = "public, max-age=300"

    return response
