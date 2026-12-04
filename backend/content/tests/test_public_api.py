from datetime import timedelta

import pytest

from django.core.cache import cache
from django.utils import timezone

from content.models import Category, Post, Report, Tag
from content.public_views import (
    _extract_client_ip,
    get_current_cache_minute,
)

from tenants.context import (
            get_current_tenant_id,
            tenant_context,
            reset_current_tenant_id,
            set_current_tenant_id,
        )
from tenants.cache import get_publication_slug_cache_version
from tenants.models import Publication



pytestmark = pytest.mark.django_db



BASE_URL = "/api/public"


def publication_url(slug):
    return f"{BASE_URL}/{slug}/"


def posts_url(slug):
    return f"{BASE_URL}/{slug}/posts/"


def post_detail_url(publication_slug, post_slug):
    return f"{posts_url(publication_slug)}{post_slug}/"


def taxonomies_url(slug):
    return f"{BASE_URL}/{slug}/taxonomies/"


def report_url(publication_slug, post_slug):
    return (
        f"{post_detail_url(publication_slug, post_slug)}"
        "report/"
    )


def create_public_post(
    publication,
    author,
    category=None,
    tags=None,
    title="Public Test Post",
    slug=None,
    status=Post.Status.PUBLISHED,
    published_at=None,
):
    """
    Create a post inside its tenant context.

    Post.save() automatically sanitizes content_html and generates
    a tenant-scoped slug.
    """

    if published_at is None and status == Post.Status.PUBLISHED:
        published_at = timezone.now() - timedelta(minutes=5)

    with tenant_context(publication.id):
        post = Post.objects.create(
            tenant=publication,
            author=author,
            category=category,
            title=title,
            slug=slug or "",
            excerpt="Public test excerpt",
            content_html="<p>Public test content</p>",
            status=status,
            published_at=published_at,
        )

        if tags:
            post.set_tags(tags)

    return post


def get_response_posts(response):
    """
    Extract posts from a paginated or unpaginated response.
    """

    data = response.data

    if isinstance(data, dict) and "results" in data:
        return data["results"]

    return data



@pytest.fixture(autouse=True)
def clear_public_cache():
    cache.clear()
    yield
    cache.clear()



class TestPublicPublicationAPI:

    def test_publication_cache_hit_skips_database(
        self,
        api_client,
        tenant_setup,
        django_assert_num_queries,
    ):
        slug = tenant_setup["pub_a"].slug
        version = get_publication_slug_cache_version(slug)
        cached_data = {"slug": slug, "name": "Cached publication"}
        cache.set(
            f"pub:{slug}:v{version}:publication",
            cached_data,
            timeout=300,
        )

        with django_assert_num_queries(0):
            response = api_client.get(publication_url(slug))

        assert response.status_code == 200
        assert response.data == cached_data

    def test_publication_profile_returns_200(
        self,
        api_client,
        tenant_setup,
    ):
        publication = tenant_setup["pub_a"]

        response = api_client.get(
            publication_url(publication.slug)
        )

        assert response.status_code == 200

    def test_publication_profile_contains_public_fields(
        self,
        api_client,
        tenant_setup,
    ):
        publication = tenant_setup["pub_a"]

        response = api_client.get(
            publication_url(publication.slug)
        )

        assert response.status_code == 200

        assert response.data["name"] == publication.name
        assert response.data["slug"] == publication.slug

        expected_fields = {
            "id",
            "name",
            "slug",
            "description",
            "logo_url",
            "theme_config",
            "created_at",
        }

        assert set(response.data.keys()) == expected_fields

    def test_nonexistent_publication_returns_404(
        self,
        api_client,
    ):
        response = api_client.get(
            publication_url("does-not-exist")
        )

        assert response.status_code == 404

    def test_inactive_publication_returns_404(
        self,
        api_client,
        tenant_setup,
    ):
        publication = tenant_setup["pub_a"]

        publication.is_active = False
        publication.save(update_fields=["is_active"])

        response = api_client.get(
            publication_url(publication.slug)
        )

        assert response.status_code == 404

    def test_publication_slug_is_normalized(
        self,
        api_client,
        tenant_setup,
    ):
        publication = tenant_setup["pub_a"]

        response = api_client.get(
            f"{BASE_URL}/{publication.slug.upper()}/"
        )

        assert response.status_code == 200

    def test_publication_profile_is_cached(
        self,
        api_client,
        tenant_setup,
        monkeypatch,
    ):

        publication = tenant_setup["pub_a"]

        first_response = api_client.get(
            publication_url(publication.slug)
        )

        assert first_response.status_code == 200

        def fail_serializer(*args, **kwargs):
            raise AssertionError(
                "Serializer should not execute on cache hit."
            )

        monkeypatch.setattr(
            "content.public_views.PublicPublicationSerializer",
            fail_serializer,
        )


        second_response = api_client.get(
            publication_url(publication.slug)
        )

        assert second_response.status_code == 200
        assert second_response.data == first_response.data


class TestFeaturedPublicationsAPI:

    def test_featured_publications_include_counts_and_latest_articles(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup
        now = timezone.now()
        create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Older article",
            published_at=now - timedelta(days=3),
        )
        create_public_post(
            data["pub_a"],
            data["author_a2"],
            title="Second newest article",
            published_at=now - timedelta(days=2),
        )
        create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Newest article",
            published_at=now - timedelta(days=1),
        )

        response = api_client.get(f"{BASE_URL}/featured/")

        assert response.status_code == 200
        assert response.data["count"] == 2
        publications = {
            publication["id"]: publication
            for publication in response.data["results"]
        }

        featured = publications[str(data["pub_a"].id)]
        assert featured["published_posts_count"] == 3
        assert [
            article["title"]
            for article in featured["latest_articles"]
        ] == ["Newest article", "Second newest article"]
        assert featured["latest_articles"][0]["author_name"] == "Author A1"

        empty_publication = publications[str(data["pub_b"].id)]
        assert empty_publication["published_posts_count"] == 0
        assert empty_publication["latest_articles"] == []


class TestPublicPostListAPI:

    def test_post_list_cache_hit_skips_database(
        self,
        api_client,
        tenant_setup,
        django_assert_num_queries,
    ):
        slug = tenant_setup["pub_a"].slug
        version = get_publication_slug_cache_version(slug)
        cached_data = {
            "count": 0,
            "next": None,
            "previous": None,
            "results": [],
        }
        cache.set(
            f"pub:{slug}:v{version}:posts:p1:ps10:cat:tag",
            cached_data,
            timeout=300,
        )

        with django_assert_num_queries(0):
            response = api_client.get(posts_url(slug))

        assert response.status_code == 200
        assert response.data == cached_data

    def test_public_post_list_returns_200(
        self,
        api_client,
        tenant_setup,
    ):
        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

    def test_only_published_posts_are_visible(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        published = create_public_post(
            data["pub_a"],
            data["author_a1"],
            data["cat_a"],
            title="Visible Published Post",
        )

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

        posts = get_response_posts(response)

        post_slugs = {
            post["slug"]
            for post in posts
        }

        assert published.slug in post_slugs

        assert data["post_a1"].slug not in post_slugs
        assert data["post_a2"].slug not in post_slugs

    def test_archived_posts_are_not_visible(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        archived = create_public_post(
            data["pub_a"],
            data["author_a1"],
            status=Post.Status.ARCHIVED,
            title="Archived Post",
        )

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

        post_slugs = {
            post["slug"]
            for post in get_response_posts(response)
        }

        assert archived.slug not in post_slugs

    def test_future_scheduled_posts_are_not_visible(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        future_post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Future Scheduled Post",
            published_at=timezone.now() + timedelta(days=2),
        )

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

        post_slugs = {
            post["slug"]
            for post in get_response_posts(response)
        }

        assert future_post.slug not in post_slugs

    def test_draft_posts_are_not_visible(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        draft = data["post_a1"]

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

        post_slugs = {
            post["slug"]
            for post in get_response_posts(response)
        }

        assert draft.slug not in post_slugs

    def test_cross_tenant_posts_are_not_visible(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        beta_post = create_public_post(
            data["pub_b"],
            data["owner_b"],
            data["cat_b"],
            title="Beta Public Post",
        )

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

        post_slugs = {
            post["slug"]
            for post in get_response_posts(response)
        }

        assert beta_post.slug not in post_slugs

    def test_post_list_excludes_content_html(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Lightweight Post",
        )

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

        posts = get_response_posts(response)

        assert posts

        for post in posts:
            assert "content_html" not in post

    def test_post_list_excludes_private_author_information(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Privacy Test Post",
        )

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

        posts = get_response_posts(response)

        for post in posts:
            author = post["author"]

            assert "email" not in author
            assert "password" not in author
            assert "is_staff" not in author
            assert "is_superuser" not in author

    def test_pagination_works(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        for index in range(12):
            create_public_post(
                data["pub_a"],
                data["author_a1"],
                title=f"Pagination Post {index}",
            )

        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200
        assert "results" in response.data
        assert "count" in response.data
        assert "next" in response.data
        assert "previous" in response.data

        assert len(response.data["results"]) == 10

    def test_custom_page_size(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        for index in range(5):
            create_public_post(
                data["pub_a"],
                data["author_a1"],
                title=f"Page Size Post {index}",
            )

        response = api_client.get(
            posts_url("alpha-blog") + "?page_size=2"
        )

        assert response.status_code == 200
        assert len(response.data["results"]) == 2

    def test_maximum_page_size_is_enforced(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        for index in range(55):
            create_public_post(
                data["pub_a"],
                data["author_a1"],
                title=f"Maximum Page Size Post {index}",
            )

        response = api_client.get(
            posts_url("alpha-blog") + "?page_size=100"
        )

        assert response.status_code == 200
        assert len(response.data["results"]) <= 50


class TestPublicPostFiltering:

    def test_filter_posts_by_category(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            category=data["cat_a"],
            title="Technology Category Post",
        )

        response = api_client.get(
            posts_url("alpha-blog")
            + "?category=alpha-tech"
        )

        assert response.status_code == 200

        post_slugs = {
            item["slug"]
            for item in get_response_posts(response)
        }

        assert post.slug in post_slugs

    def test_filter_posts_by_tag(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            tags=[data["tag_a"]],
            title="Python Tagged Post",
        )

        response = api_client.get(
            posts_url("alpha-blog")
            + "?tag=python"
        )

        assert response.status_code == 200

        post_slugs = {
            item["slug"]
            for item in get_response_posts(response)
        }

        assert post.slug in post_slugs

    def test_category_filter_is_case_insensitive(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        create_public_post(
            data["pub_a"],
            data["author_a1"],
            category=data["cat_a"],
            title="Category Case Test",
        )

        response = api_client.get(
            posts_url("alpha-blog")
            + "?category=ALPHA-TECH"
        )

        assert response.status_code == 200
        assert response.data["count"] >= 1

    def test_tag_filter_is_case_insensitive(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        create_public_post(
            data["pub_a"],
            data["author_a1"],
            tags=[data["tag_a"]],
            title="Tag Case Test",
        )

        response = api_client.get(
            posts_url("alpha-blog")
            + "?tag=PYTHON"
        )

        assert response.status_code == 200
        assert response.data["count"] >= 1

    def test_search_finds_matching_post(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Unique Django Search Example",
        )

        response = api_client.get(
            posts_url("alpha-blog")
            + "?q=Unique Django Search Example"
        )

        assert response.status_code == 200

        post_slugs = {
            item["slug"]
            for item in get_response_posts(response)
        }

        assert post.slug in post_slugs

    def test_search_does_not_return_other_tenant_posts(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        beta_post = create_public_post(
            data["pub_b"],
            data["owner_b"],
            title="Exclusive Beta Search Phrase",
        )

        response = api_client.get(
            posts_url("alpha-blog")
            + "?q=Exclusive Beta Search Phrase"
        )

        assert response.status_code == 200

        post_slugs = {
            item["slug"]
            for item in get_response_posts(response)
        }

        assert beta_post.slug not in post_slugs

    def test_unknown_category_returns_empty_results(
        self,
        api_client,
        tenant_setup,
    ):
        response = api_client.get(
            posts_url("alpha-blog")
            + "?category=unknown-category"
        )

        assert response.status_code == 200
        assert response.data["count"] == 0

    def test_unknown_tag_returns_empty_results(
        self,
        api_client,
        tenant_setup,
    ):
        response = api_client.get(
            posts_url("alpha-blog")
            + "?tag=unknown-tag"
        )

        assert response.status_code == 200
        assert response.data["count"] == 0


class TestPublicPostDetailAPI:

    def test_public_post_detail_returns_200(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Public Detail Post",
        )

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 200

        assert response.data["id"] == str(post.id)
        assert response.data["title"] == post.title

    def test_post_detail_contains_full_content(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Full Content Post",
        )

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 200

        assert "content_html" in response.data
        assert response.data["content_html"] == (
            "<p>Public test content</p>"
        )

    def test_post_detail_sanitizes_stored_content_html_on_read(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup
        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Sanitized Detail Post",
        )

        with tenant_context(data["pub_a"].id):
            Post.objects.filter(pk=post.pk).update(
                content_html='<p>Safe</p><script>alert("x")</script>'
            )

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 200
        assert response.data["content_html"] == "<p>Safe</p>"

    def test_draft_post_detail_returns_404(
        self,
        api_client,
        tenant_setup,
    ):
        post = tenant_setup["post_a1"]

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 404

    def test_archived_post_detail_returns_404(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            status=Post.Status.ARCHIVED,
            title="Archived Detail Post",
        )

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 404

    def test_future_post_detail_returns_404(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Future Detail Post",
            published_at=timezone.now() + timedelta(days=1),
        )

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 404

    def test_cross_tenant_post_detail_returns_404(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_b"],
            data["owner_b"],
            title="Beta Private Detail",
        )

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 404

    def test_nonexistent_post_returns_404(
        self,
        api_client,
        tenant_setup,
    ):
        response = api_client.get(
            post_detail_url(
                "alpha-blog",
                "does-not-exist",
            )
        )

        assert response.status_code == 404

    def test_detail_does_not_expose_author_email(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Author Privacy Detail",
        )

        response = api_client.get(
            post_detail_url("alpha-blog", post.slug)
        )

        assert response.status_code == 200

        assert "email" not in response.data["author"]


class TestPublicTaxonomiesAPI:

    def test_taxonomy_cache_hit_skips_database(
        self,
        api_client,
        tenant_setup,
        django_assert_num_queries,
    ):
        slug = tenant_setup["pub_a"].slug
        version = get_publication_slug_cache_version(slug)
        cached_data = {"categories": [], "tags": []}
        cache.set(
            f"pub:{slug}:v{version}:taxonomies:m{get_current_cache_minute()}",
            cached_data,
            timeout=300,
        )

        with django_assert_num_queries(0):
            response = api_client.get(taxonomies_url(slug))

        assert response.status_code == 200
        assert response.data == cached_data

    def test_taxonomies_returns_200(
        self,
        api_client,
        tenant_setup,
    ):
        response = api_client.get(
            taxonomies_url("alpha-blog")
        )

        assert response.status_code == 200

    def test_taxonomies_contains_categories_and_tags(
        self,
        api_client,
        tenant_setup,
    ):
        response = api_client.get(
            taxonomies_url("alpha-blog")
        )

        assert response.status_code == 200

        assert "categories" in response.data
        assert "tags" in response.data

    def test_category_is_returned(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        response = api_client.get(
            taxonomies_url("alpha-blog")
        )

        assert response.status_code == 200

        category_slugs = {
            category["slug"]
            for category in response.data["categories"]
        }

        assert data["cat_a"].slug in category_slugs

    def test_tag_is_returned(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        response = api_client.get(
            taxonomies_url("alpha-blog")
        )

        assert response.status_code == 200

        tag_slugs = {
            tag["slug"]
            for tag in response.data["tags"]
        }

        assert data["tag_a"].slug in tag_slugs

    def test_category_count_excludes_drafts(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        create_public_post(
            data["pub_a"],
            data["author_a1"],
            category=data["cat_a"],
            title="Published Category Count",
        )

        response = api_client.get(
            taxonomies_url("alpha-blog")
        )

        assert response.status_code == 200

        category = next(
            item
            for item in response.data["categories"]
            if item["slug"] == data["cat_a"].slug
        )

        assert category["post_count"] == 1

    def test_category_count_excludes_future_posts(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        create_public_post(
            data["pub_a"],
            data["author_a1"],
            category=data["cat_a"],
            title="Future Category Count",
            published_at=timezone.now() + timedelta(days=2),
        )

        response = api_client.get(
            taxonomies_url("alpha-blog")
        )

        category = next(
            item
            for item in response.data["categories"]
            if item["slug"] == data["cat_a"].slug
        )

        assert category["post_count"] == 0

    def test_taxonomies_are_tenant_scoped(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        response = api_client.get(
            taxonomies_url("alpha-blog")
        )

        assert response.status_code == 200

        category_slugs = {
            item["slug"]
            for item in response.data["categories"]
        }

        tag_slugs = {
            item["slug"]
            for item in response.data["tags"]
        }

        assert data["cat_b"].slug not in category_slugs
        assert data["tag_b"].slug not in tag_slugs


class TestPublicPostReportAPI:

    @pytest.fixture(autouse=True)
    def configure_report_throttle(self, settings):
        settings.REST_FRAMEWORK = {
            **getattr(settings, "REST_FRAMEWORK", {}),
            "DEFAULT_THROTTLE_RATES": {
                **getattr(settings, "REST_FRAMEWORK", {}).get(
                    "DEFAULT_THROTTLE_RATES", {}
                ),
                "public_report": "100/hour",
            },
        }

    def test_report_published_post(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Reportable Post",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.SPAM,
                "details": "This post contains spam.",
            },
            format="json",
        )

        assert response.status_code == 201

        assert response.data["detail"] == (
            "Report submitted successfully."
        )

        assert "report" in response.data

    def test_report_defaults_to_other_reason(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Default Report Post",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {},
            format="json",
        )

        assert response.status_code == 201
        assert response.data["report"]["reason"] == (
            Report.Reason.OTHER
        )

    def test_report_rejects_invalid_reason(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Invalid Report Reason",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": "invalid-reason",
            },
            format="json",
        )

        assert response.status_code == 400

    def test_report_details_max_length(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Long Report Details",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.OTHER,
                "details": "x" * 1001,
            },
            format="json",
        )

        assert response.status_code == 400

    def test_report_rejects_draft_post(
        self,
        api_client,
        tenant_setup,
    ):
        post = tenant_setup["post_a1"]

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.SPAM,
            },
            format="json",
        )

        assert response.status_code == 404

    def test_report_rejects_future_post(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Future Report Post",
            published_at=timezone.now() + timedelta(days=1),
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.SPAM,
            },
            format="json",
        )

        assert response.status_code == 404

    def test_report_rejects_cross_tenant_post(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_b"],
            data["owner_b"],
            title="Cross Tenant Report",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.SPAM,
            },
            format="json",
        )

        assert response.status_code == 404

    def test_report_associations_are_server_controlled(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Server Controlled Report",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.SPAM,
                "details": "Suspicious content.",
                "tenant": str(data["pub_b"].id),
                "post": str(data["post_b"].id),
                "reporter_ip_hash": "attacker-controlled",
                "status": Report.Status.DISMISSED,
            },
            format="json",
        )

        assert response.status_code == 201

        report_id = response.data["report"]["id"]

        with tenant_context(data["pub_a"].id):
            report = Report.objects.get(pk=report_id)

            assert report.tenant_id == data["pub_a"].id
            assert report.post_id == post.id
            assert report.status == Report.Status.OPEN
            assert report.reporter_ip_hash != (
                "attacker-controlled"
            )

    def test_report_ip_is_hashed(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="IP Hash Report",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.SPAM,
            },
            format="json",
            REMOTE_ADDR="192.0.2.10",
        )

        assert response.status_code == 201

        report_id = response.data["report"]["id"]

        with tenant_context(data["pub_a"].id):
            report = Report.objects.get(pk=report_id)

            assert len(report.reporter_ip_hash) == 64
            assert report.reporter_ip_hash != "192.0.2.10"

    def test_duplicate_open_report_is_rejected(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Duplicate Report Post",
        )

        payload = {
            "reason": Report.Reason.SPAM,
            "details": "Spam content.",
        }

        first_response = api_client.post(
            report_url("alpha-blog", post.slug),
            payload,
            format="json",
            REMOTE_ADDR="192.0.2.20",
        )

        second_response = api_client.post(
            report_url("alpha-blog", post.slug),
            payload,
            format="json",
            REMOTE_ADDR="192.0.2.20",
        )

        assert first_response.status_code == 201

        assert second_response.status_code == 429

        assert second_response.data["detail"] == (
            "You have already reported this post."
        )

    def test_different_ips_can_report_same_post(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Different IP Report",
        )

        url = report_url("alpha-blog", post.slug)

        first_response = api_client.post(
            url,
            {"reason": Report.Reason.SPAM},
            format="json",
            REMOTE_ADDR="192.0.2.30",
        )

        second_response = api_client.post(
            url,
            {"reason": Report.Reason.HARASSMENT},
            format="json",
            REMOTE_ADDR="192.0.2.31",
        )

        assert first_response.status_code == 201
        assert second_response.status_code == 201

    def test_report_endpoint_applies_public_report_throttle(
        self,
        api_client,
        tenant_setup,
        settings,
    ):
        data = tenant_setup
        settings.REST_FRAMEWORK = {
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {
                **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
                "public_report": "1/hour",
            },
            "NUM_PROXIES": 1,
        }
        first_post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="First Throttle Report",
        )
        second_post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Second Throttle Report",
        )

        first_response = api_client.post(
            report_url("alpha-blog", first_post.slug),
            {"reason": Report.Reason.SPAM},
            format="json",
            REMOTE_ADDR="192.0.2.40",
        )
        second_response = api_client.post(
            report_url("alpha-blog", second_post.slug),
            {"reason": Report.Reason.SPAM},
            format="json",
            REMOTE_ADDR="192.0.2.40",
        )

        assert first_response.status_code == 201
        assert second_response.status_code == 429

    def test_report_ip_uses_address_from_trusted_proxy_chain(self, settings):
        settings.REST_FRAMEWORK = {
            **settings.REST_FRAMEWORK,
            "NUM_PROXIES": 1,
        }
        request = type(
            "Request",
            (),
            {
                "META": {
                    "HTTP_X_FORWARDED_FOR": (
                        "198.51.100.99, 192.0.2.10, 192.0.2.20"
                    ),
                    "REMOTE_ADDR": "192.0.2.20",
                }
            },
        )()

        assert _extract_client_ip(request) == "192.0.2.20"


class TestPublicReadThrottling:

    def test_public_read_endpoints_are_rate_limited(
        self,
        api_client,
        tenant_setup,
        settings,
    ):
        settings.REST_FRAMEWORK = {
            **settings.REST_FRAMEWORK,
            "DEFAULT_THROTTLE_RATES": {
                **settings.REST_FRAMEWORK["DEFAULT_THROTTLE_RATES"],
                "public_read": "1/hour",
            },
            "NUM_PROXIES": 1,
        }

        first_response = api_client.get(
            publication_url(tenant_setup["pub_a"].slug),
            REMOTE_ADDR="192.0.2.77",
        )
        second_response = api_client.get(
            publication_url(tenant_setup["pub_a"].slug),
            REMOTE_ADDR="192.0.2.77",
        )

        assert first_response.status_code == 200
        assert second_response.status_code == 429


class TestPublicSlugCacheInvalidation:

    @pytest.mark.django_db(transaction=True)
    def test_public_model_changes_bump_slug_cache_version(
        self, tenant_setup
    ):
        publication = tenant_setup["pub_a"]
        author = tenant_setup["author_a1"]

        def version():
            return get_publication_slug_cache_version(
                publication.slug
            )

        before = version()
        with tenant_context(publication.id):
            post = Post.objects.create(
                tenant=publication,
                author=author,
                title="Draft cache signal post",
                status=Post.Status.DRAFT,
            )
        assert version() > before

        before = version()
        with tenant_context(publication.id):
            post.delete()
        assert version() > before

        before = version()
        with tenant_context(publication.id):
            category = Category.objects.create(
                tenant=publication,
                name="Cache signal category",
            )
        assert version() > before

        before = version()
        with tenant_context(publication.id):
            category.delete()
        assert version() > before

        before = version()
        with tenant_context(publication.id):
            tag = Tag.objects.create(
                tenant=publication,
                name="Cache signal tag",
            )
        assert version() > before

        before = version()
        with tenant_context(publication.id):
            tag.delete()
        assert version() > before

        before = version()
        publication.description = "Updated publication description"
        publication.save()
        assert version() > before

        old_slug = publication.slug
        old_version = version()
        publication.slug = f"{old_slug}-renamed"
        publication.save()
        assert get_publication_slug_cache_version(old_slug) > old_version

        deleted_publication = Publication.objects.create(
            name="Cache signal deletion",
            slug="cache-signal-deletion",
            owner=tenant_setup["owner_a"],
        )
        delete_slug = deleted_publication.slug
        delete_version = get_publication_slug_cache_version(delete_slug)
        deleted_publication.delete()
        assert (
            get_publication_slug_cache_version(delete_slug)
            > delete_version
        )


class TestPublicTenantContext:

    def test_public_request_restores_python_tenant_context(
        self,
        api_client,
        tenant_setup,
    ):

        assert get_current_tenant_id() is None

        response = api_client.get(
            publication_url("alpha-blog")
        )

        assert response.status_code == 200
        assert get_current_tenant_id() is None

    def test_public_request_restores_previous_tenant_context(
        self,
        api_client,
        tenant_setup,
    ):
        

        previous_token = set_current_tenant_id(
            tenant_setup["pub_b"].id
        )

        try:
            response = api_client.get(
                publication_url("alpha-blog")
            )

            assert response.status_code == 200

            assert get_current_tenant_id() == (
                tenant_setup["pub_b"].id
            )

        finally:
            reset_current_tenant_id(previous_token)

    def test_public_request_does_not_require_authentication(
        self,
        api_client,
        tenant_setup,
    ):
        response = api_client.get(
            posts_url("alpha-blog")
        )

        assert response.status_code == 200

    def test_public_report_does_not_require_authentication(
        self,
        api_client,
        tenant_setup,
    ):
        data = tenant_setup

        post = create_public_post(
            data["pub_a"],
            data["author_a1"],
            title="Unauthenticated Report",
        )

        response = api_client.post(
            report_url("alpha-blog", post.slug),
            {
                "reason": Report.Reason.OTHER,
            },
            format="json",
        )

        assert response.status_code == 201

