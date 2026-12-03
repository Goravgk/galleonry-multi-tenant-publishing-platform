
from datetime import timedelta
from urllib.parse import urlparse
from xml.etree import ElementTree as ET

import pytest

from django.db import connection, transaction
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from content.models import Post
from tenants.context import (
    reset_current_tenant_id,
    set_current_tenant_id,
)


pytestmark = pytest.mark.django_db


# ============================================================
# CONSTANTS
# ============================================================

FRONTEND_URL = "https://example-frontend.vercel.app"

SITEMAP_NS = {
    "sm": "http://www.sitemaps.org/schemas/sitemap/0.9",
}

CONTENT_NS = (
    "{http://purl.org/rss/1.0/modules/content/}encoded"
)

ATOM_NS = (
    "{http://www.w3.org/2005/Atom}link"
)

MAX_FEED_ITEMS = 20
MAX_SITEMAP_ITEMS = 5000


# ============================================================
# FIXTURES
# ============================================================

@pytest.fixture(autouse=True)
def configure_frontend_url(settings):
    settings.FRONTEND_URL = FRONTEND_URL


@pytest.fixture
def feed_urls(tenant_setup):
    publication = tenant_setup["pub_a"]

    return {
        "rss": reverse(
            "public_content:publication-rss",
            kwargs={
                "publication_slug": publication.slug,
            },
        ),
        "sitemap": reverse(
            "public_content:publication-sitemap",
            kwargs={
                "publication_slug": publication.slug,
            },
        ),
    }


@pytest.fixture
def feed_posts(tenant_setup):
    publication = tenant_setup["pub_a"]
    author = tenant_setup["owner_a"]
    category = tenant_setup["cat_a"]

    now = timezone.now()

    published = create_tenant_post(
        publication,
        author,
        category,
        title="Published Article",
        slug="published-article",
        excerpt="A short article description.",
        content_html="<p>Published article content.</p>",
        status=Post.Status.PUBLISHED,
        published_at=now - timedelta(hours=2),
    )

    draft = create_tenant_post(
        publication,
        author,
        category,
        title="Draft Article",
        slug="draft-article",
        status=Post.Status.DRAFT,
    )

    scheduled = create_tenant_post(
        publication,
        author,
        category,
        title="Scheduled Article",
        slug="scheduled-article",
        status=Post.Status.PUBLISHED,
        published_at=now + timedelta(days=2),
    )

    archived = create_tenant_post(
        publication,
        author,
        category,
        title="Archived Article",
        slug="archived-article",
        status=Post.Status.ARCHIVED,
        published_at=now - timedelta(days=1),
    )

    return {
        "published": published,
        "draft": draft,
        "scheduled": scheduled,
        "archived": archived,
    }


# ============================================================
# HELPERS
# ============================================================

def create_tenant_post(
    tenant,
    author,
    category,
    **kwargs,
):
    """
    Create a tenant-scoped post with PostgreSQL RLS context.
    """
    token = set_current_tenant_id(tenant.id)

    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT set_config("
                    "'app.current_tenant_id', %s, true"
                    ")",
                    [str(tenant.id)],
                )

            return Post.objects.create(
                tenant=tenant,
                author=author,
                category=category,
                **kwargs,
            )

    finally:
        reset_current_tenant_id(token)


def parse_xml(response):
    return ET.fromstring(response.content)


def get_rss_items(response):
    root = parse_xml(response)

    channel = root.find("channel")

    assert channel is not None

    return channel.findall("item")


def get_sitemap_urls(response):
    root = parse_xml(response)

    return root.findall(
        "sm:url",
        SITEMAP_NS,
    )


# ============================================================
# RSS TESTS
# ============================================================

class TestPublicationRSS:

    def test_rss_returns_200(
        self,
        client,
        feed_urls,
    ):
        response = client.get(feed_urls["rss"])

        assert response.status_code == 200

        assert response["Content-Type"].startswith(
            "application/rss+xml"
        )

    def test_rss_contains_valid_structure(
        self,
        client,
        feed_urls,
    ):
        response = client.get(feed_urls["rss"])

        root = parse_xml(response)

        assert root.tag == "rss"
        assert root.attrib.get("version") == "2.0"

        channel = root.find("channel")

        assert channel is not None
        assert channel.find("title") is not None
        assert channel.find("link") is not None
        assert channel.find("description") is not None

    def test_rss_contains_publication_metadata(
        self,
        client,
        feed_urls,
        tenant_setup,
    ):
        response = client.get(feed_urls["rss"])

        root = parse_xml(response)
        channel = root.find("channel")

        publication = tenant_setup["pub_a"]

        assert channel.findtext(
            "title"
        ) == strip_tags(publication.name)

        expected_description = (
            publication.description
            or f"Latest articles from {publication.name}."
        )

        expected_description = strip_tags(
            expected_description
        )

        expected_description = " ".join(
            expected_description.split()
        )

        assert channel.findtext(
            "description"
        ) == expected_description

        expected_blog_url = (
            f"{FRONTEND_URL}/blog/{publication.slug}"
        )

        assert channel.findtext(
            "link"
        ) == expected_blog_url

    def test_rss_atom_self_link_uses_backend_url(
        self,
        client,
        feed_urls,
    ):
        response = client.get(feed_urls["rss"])

        root = parse_xml(response)
        channel = root.find("channel")

        assert channel is not None

        atom_link = channel.find(ATOM_NS)

        assert atom_link is not None
        assert atom_link.attrib["rel"] == "self"

        assert atom_link.attrib["type"] == (
            "application/rss+xml"
        )

        assert urlparse(
            atom_link.attrib["href"]
        ).path == feed_urls["rss"]

    def test_rss_contains_only_published_due_posts(
        self,
        client,
        feed_urls,
        feed_posts,
    ):
        response = client.get(feed_urls["rss"])

        items = get_rss_items(response)

        titles = [
            item.findtext("title")
            for item in items
        ]

        assert "Published Article" in titles
        assert "Draft Article" not in titles
        assert "Scheduled Article" not in titles
        assert "Archived Article" not in titles

    def test_rss_article_has_canonical_url_and_guid(
        self,
        client,
        feed_urls,
        feed_posts,
        tenant_setup,
    ):
        response = client.get(feed_urls["rss"])

        items = get_rss_items(response)

        assert len(items) == 1

        item = items[0]

        publication = tenant_setup["pub_a"]
        post = feed_posts["published"]

        expected_url = (
            f"{FRONTEND_URL}/blog/"
            f"{publication.slug}/{post.slug}"
        )

        assert item.findtext("link") == expected_url

        guid = item.find("guid")

        assert guid is not None
        assert guid.text == expected_url

        assert guid.attrib.get(
            "isPermaLink"
        ) == "true"

    def test_rss_article_contains_excerpt(
        self,
        client,
        feed_urls,
        feed_posts,
    ):
        response = client.get(feed_urls["rss"])

        items = get_rss_items(response)

        assert len(items) == 1

        assert items[0].findtext(
            "description"
        ) == "A short article description."

    def test_rss_article_contains_full_html_content(
        self,
        client,
        feed_urls,
        feed_posts,
    ):
        response = client.get(feed_urls["rss"])

        items = get_rss_items(response)

        assert len(items) == 1

        content = items[0].find(CONTENT_NS)

        assert content is not None

        assert (
            "<p>Published article content.</p>"
            in content.text
        )

    def test_rss_strips_illegal_xml_characters(
        self,
        client,
        feed_urls,
        tenant_setup,
    ):
        create_tenant_post(
            tenant_setup["pub_a"],
            tenant_setup["owner_a"],
            tenant_setup["cat_a"],
            title="Control\x07Char\x0bTest",
            slug="control-char-test",
            content_html=(
                "<p>Body with\x0bvertical tab.</p>"
            ),
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        response = client.get(feed_urls["rss"])

        assert response.status_code == 200

        root = parse_xml(response)

        item = root.find(".//item")

        assert item is not None

        assert item.findtext("title") == (
            "ControlCharTest"
        )

    def test_rss_strips_html_from_publication_metadata(
        self,
        client,
        feed_urls,
        tenant_setup,
    ):
        publication = tenant_setup["pub_a"]

        original_name = publication.name
        original_description = publication.description

        try:
            publication.name = "<b>Test Publication</b>"

            publication.description = (
                "<p>Clean <strong>description</strong></p>"
            )

            publication.save(
                update_fields=[
                    "name",
                    "description",
                ]
            )

            response = client.get(feed_urls["rss"])

            root = parse_xml(response)
            channel = root.find("channel")

            assert channel.findtext(
                "title"
            ) == "Test Publication"

            assert channel.findtext(
                "description"
            ) == "Clean description"

        finally:
            publication.name = original_name
            publication.description = original_description

            publication.save(
                update_fields=[
                    "name",
                    "description",
                ]
            )

    # --------------------------------------------------------
    # NEW: RSS fallback description
    # --------------------------------------------------------

    def test_rss_uses_content_when_excerpt_is_empty(
        self,
        client,
        feed_urls,
        tenant_setup,
    ):
        post = create_tenant_post(
            tenant_setup["pub_a"],
            tenant_setup["owner_a"],
            tenant_setup["cat_a"],
            title="Fallback Description Article",
            slug="fallback-description",
            excerpt="",
            content_html=(
                "<p>This is the fallback article description.</p>"
            ),
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        response = client.get(feed_urls["rss"])

        items = get_rss_items(response)

        item = next(
            item
            for item in items
            if item.findtext("title") == post.title
        )

        assert item.findtext("description") == (
            "This is the fallback article description."
        )

    # --------------------------------------------------------
    # NEW: RSS fallback description truncation
    # --------------------------------------------------------

    def test_rss_truncates_long_fallback_description(
        self,
        client,
        feed_urls,
        tenant_setup,
    ):
        long_content = "A" * 300

        post = create_tenant_post(
            tenant_setup["pub_a"],
            tenant_setup["owner_a"],
            tenant_setup["cat_a"],
            title="Long Description Article",
            slug="long-description",
            excerpt="",
            content_html=f"<p>{long_content}</p>",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now(),
        )

        response = client.get(feed_urls["rss"])

        items = get_rss_items(response)

        item = next(
            item
            for item in items
            if item.findtext("title") == post.title
        )

        description = item.findtext("description")

        assert description == ("A" * 240) + "..."
        assert len(description) == 243
        assert description.endswith("...")

    def test_rss_has_public_cache_header(
        self,
        client,
        feed_urls,
    ):
        response = client.get(feed_urls["rss"])

        assert response["Cache-Control"] == (
            "public, max-age=300"
        )

    def test_rss_rejects_post(
        self,
        client,
        feed_urls,
    ):
        response = client.post(feed_urls["rss"])

        assert response.status_code == 405

    def test_rss_limits_articles_to_20(
        self,
        client,
        feed_urls,
        tenant_setup,
    ):
        publication = tenant_setup["pub_a"]

        now = timezone.now()

        for index in range(25):
            create_tenant_post(
                publication,
                tenant_setup["owner_a"],
                tenant_setup["cat_a"],
                title=f"Feed Article {index}",
                slug=f"feed-article-{index}",
                status=Post.Status.PUBLISHED,
                published_at=now - timedelta(
                    minutes=index + 1
                ),
            )

        response = client.get(feed_urls["rss"])

        assert response.status_code == 200

        items = get_rss_items(response)

        assert len(items) == MAX_FEED_ITEMS

        assert items[0].findtext(
            "title"
        ) == "Feed Article 0"

        assert items[-1].findtext(
            "title"
        ) == "Feed Article 19"

    def test_rss_unknown_publication_returns_404(
        self,
        client,
    ):
        url = reverse(
            "public_content:publication-rss",
            kwargs={
                "publication_slug": "missing-publication",
            },
        )

        response = client.get(url)

        assert response.status_code == 404


# ============================================================
# SITEMAP TESTS
# ============================================================

class TestPublicationSitemap:

    def test_sitemap_returns_200(
        self,
        client,
        feed_urls,
    ):
        response = client.get(feed_urls["sitemap"])

        assert response.status_code == 200

        assert response["Content-Type"].startswith(
            "application/xml"
        )

    def test_sitemap_contains_valid_xml_structure(
        self,
        client,
        feed_urls,
    ):
        response = client.get(feed_urls["sitemap"])

        root = parse_xml(response)

        assert root.tag == (
            "{http://www.sitemaps.org/schemas/sitemap/0.9}"
            "urlset"
        )

    def test_sitemap_includes_homepage_and_live_posts(
        self,
        client,
        feed_urls,
        feed_posts,
        tenant_setup,
    ):
        response = client.get(feed_urls["sitemap"])

        urls = get_sitemap_urls(response)

        locs = [
            item.findtext(
                "sm:loc",
                namespaces=SITEMAP_NS,
            )
            for item in urls
        ]

        publication = tenant_setup["pub_a"]

        expected_home = (
            f"{FRONTEND_URL}/blog/{publication.slug}"
        )

        expected_post = (
            f"{expected_home}/"
            f"{feed_posts['published'].slug}"
        )

        assert locs == [
            expected_home,
            expected_post,
        ]

    def test_sitemap_contains_lastmod(
        self,
        client,
        feed_urls,
        feed_posts,
    ):
        response = client.get(feed_urls["sitemap"])

        urls = get_sitemap_urls(response)

        post_lastmod = urls[1].findtext(
            "sm:lastmod",
            namespaces=SITEMAP_NS,
        )

        assert post_lastmod is not None
        assert post_lastmod.endswith("Z")

    def test_sitemap_excludes_future_posts(
        self,
        client,
        feed_urls,
        feed_posts,
    ):
        response = client.get(feed_urls["sitemap"])

        urls = get_sitemap_urls(response)

        locs = [
            item.findtext(
                "sm:loc",
                namespaces=SITEMAP_NS,
            )
            for item in urls
        ]

        assert not any(
            "scheduled-article" in loc
            for loc in locs
        )

    def test_sitemap_has_public_cache_header(
        self,
        client,
        feed_urls,
    ):
        response = client.get(feed_urls["sitemap"])

        assert response["Cache-Control"] == (
            "public, max-age=300"
        )

    def test_sitemap_rejects_post(
        self,
        client,
        feed_urls,
    ):
        response = client.post(feed_urls["sitemap"])

        assert response.status_code == 405

    def test_sitemap_unknown_publication_returns_404(
        self,
        client,
    ):
        url = reverse(
            "public_content:publication-sitemap",
            kwargs={
                "publication_slug": "missing-publication",
            },
        )

        response = client.get(url)

        assert response.status_code == 404

# ============================================================
# TENANT ISOLATION TESTS
# ============================================================

class TestFeedTenantIsolation:

    def test_rss_does_not_leak_other_tenant_posts(
        self,
        client,
        tenant_setup,
        feed_urls,
    ):
        pub_b = tenant_setup["pub_b"]

        create_tenant_post(
            pub_b,
            tenant_setup["owner_b"],
            tenant_setup["cat_b"],
            title="Confidential Tenant B Article",
            slug="confidential-tenant-b",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now()
            - timedelta(hours=1),
        )

        response = client.get(feed_urls["rss"])

        items = get_rss_items(response)

        titles = [
            item.findtext("title")
            for item in items
        ]

        assert (
            "Confidential Tenant B Article"
            not in titles
        )

    def test_sitemap_does_not_leak_other_tenant_posts(
        self,
        client,
        tenant_setup,
        feed_urls,
    ):
        pub_b = tenant_setup["pub_b"]

        create_tenant_post(
            pub_b,
            tenant_setup["owner_b"],
            tenant_setup["cat_b"],
            title="Confidential Sitemap Article",
            slug="confidential-sitemap-article",
            status=Post.Status.PUBLISHED,
            published_at=timezone.now()
            - timedelta(hours=1),
        )

        response = client.get(feed_urls["sitemap"])

        urls = get_sitemap_urls(response)

        locs = [
            item.findtext(
                "sm:loc",
                namespaces=SITEMAP_NS,
            )
            for item in urls
        ]

        assert not any(
            "confidential-sitemap-article" in loc
            for loc in locs
        )


# ============================================================
# SITEMAP ITEM LIMIT TEST
# ============================================================

@pytest.mark.slow
class TestSitemapItemLimit:

    def test_sitemap_limits_articles_to_5000(
        self,
        client,
        tenant_setup,
    ):
        publication = tenant_setup["pub_a"]

        now = timezone.now()

        # Create 5,001 published posts in batches.
        for batch_start in range(0, 5001, 500):

            posts = [
                Post(
                    tenant=publication,
                    author=tenant_setup["owner_a"],
                    category=tenant_setup["cat_a"],
                    title=f"Sitemap Article {index}",
                    slug=f"sitemap-article-{index}",
                    status=Post.Status.PUBLISHED,
                    published_at=now - timedelta(
                        minutes=index + 1
                    ),
                )
                for index in range(
                    batch_start,
                    min(batch_start + 500, 5001),
                )
            ]

            token = set_current_tenant_id(
                publication.id
            )

            try:
                with transaction.atomic():

                    with connection.cursor() as cursor:
                        cursor.execute(
                            "SELECT set_config("
                            "'app.current_tenant_id', %s, true"
                            ")",
                            [str(publication.id)],
                        )

                    Post.objects.bulk_create(posts)

            finally:
                reset_current_tenant_id(token)

        url = reverse(
            "public_content:publication-sitemap",
            kwargs={
                "publication_slug": publication.slug,
            },
        )

        response = client.get(url)

        assert response.status_code == 200

        urls = get_sitemap_urls(response)

        # One homepage + 5,000 article URLs.
        assert len(urls) == MAX_SITEMAP_ITEMS + 1

        # Verify newest-first ordering and truncation.
        locs = [
            item.findtext(
                "sm:loc",
                namespaces=SITEMAP_NS,
            )
            for item in urls
        ]

        assert locs[1].endswith(
            "/sitemap-article-0"
        )

        assert locs[-1].endswith(
            "/sitemap-article-4999"
        )
