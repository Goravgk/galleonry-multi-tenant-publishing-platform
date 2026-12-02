from datetime import timedelta

import pytest
from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Membership
from content.models import Category, Post, Tag
from tenants.cache import get_publication_cache_version
from tenants.context import tenant_context
from tenants.models import Publication

User = get_user_model()

POSTS_URL = "/api/content/posts/"
PUBLIC_POSTS_URL = "/api/public/posts/"


def post_detail_url(post_id):
    return f"{POSTS_URL}{post_id}/"


def tenant_headers(pub_slug):
    return {"HTTP_X_PUBLICATION_SLUG": pub_slug}


def get_results(response):
    if isinstance(response.data, dict) and "results" in response.data:
        return response.data["results"]
    return response.data


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def tenant_setup(db):
    owner_a = User.objects.create_user(
        email="owner_a@example.com",
        password="Password123!",
        full_name="Owner A",
    )
    editor_a = User.objects.create_user(
        email="editor_a@example.com",
        password="Password123!",
        full_name="Editor A",
    )
    author_a1 = User.objects.create_user(
        email="author_a1@example.com",
        password="Password123!",
        full_name="Author A1",
    )
    author_a2 = User.objects.create_user(
        email="author_a2@example.com",
        password="Password123!",
        full_name="Author A2",
    )
    owner_b = User.objects.create_user(
        email="owner_b@example.com",
        password="Password123!",
        full_name="Owner B",
    )

    pub_a = Publication.objects.create(
        name="Tenant A Blog",
        slug="tenant-a",
        owner=owner_a,
    )
    pub_b = Publication.objects.create(
        name="Tenant B Blog",
        slug="tenant-b",
        owner=owner_b,
    )

    Membership.objects.create(
        user=owner_a,
        publication=pub_a,
        role=Membership.Role.OWNER,
    )
    Membership.objects.create(
        user=editor_a,
        publication=pub_a,
        role=Membership.Role.EDITOR,
    )
    Membership.objects.create(
        user=author_a1,
        publication=pub_a,
        role=Membership.Role.AUTHOR,
    )
    Membership.objects.create(
        user=author_a2,
        publication=pub_a,
        role=Membership.Role.AUTHOR,
    )
    Membership.objects.create(
        user=owner_b,
        publication=pub_b,
        role=Membership.Role.OWNER,
    )

    with tenant_context(pub_a.id):
        cat_a = Category.objects.create(
            tenant=pub_a,
            name="Engineering",
            slug="engineering",
        )
        tag_a1 = Tag.objects.create(
            tenant=pub_a,
            name="Django",
            slug="django",
        )
        tag_a2 = Tag.objects.create(
            tenant=pub_a,
            name="Postgres",
            slug="postgres",
        )

    with tenant_context(pub_b.id):
        cat_b = Category.objects.create(
            tenant=pub_b,
            name="Design",
            slug="design",
        )
        tag_b = Tag.objects.create(
            tenant=pub_b,
            name="Figma",
            slug="figma",
        )

    return {
        "owner_a": owner_a,
        "editor_a": editor_a,
        "author_a1": author_a1,
        "author_a2": author_a2,
        "owner_b": owner_b,
        "pub_a": pub_a,
        "pub_b": pub_b,
        "cat_a": cat_a,
        "tag_a1": tag_a1,
        "tag_a2": tag_a2,
        "cat_b": cat_b,
        "tag_b": tag_b,
    }
@pytest.mark.django_db
class TestPostsAPI:

    def test_create_post_accepts_editor_payload_contract(
        self, api_client, tenant_setup
    ):
        publication = tenant_setup["pub_a"]
        api_client.force_authenticate(user=tenant_setup["editor_a"])

        response = api_client.post(
            POSTS_URL,
            {
                "title": "Payload Contract Post",
                "cover_image_url": "",
                "category_id": str(tenant_setup["cat_a"].id),
                "tag_ids": [str(tenant_setup["tag_a1"].id)],
            },
            format="json",
            **tenant_headers(publication.slug),
        )

        assert response.status_code == status.HTTP_201_CREATED
        assert response.data["cover_image_url"] == ""
        assert response.data["category"]["id"] == str(
            tenant_setup["cat_a"].id
        )
        assert [tag["id"] for tag in response.data["tags"]] == [
            str(tenant_setup["tag_a1"].id)
        ]

    def test_owner_and_editor_full_lifecycle(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        owner_a = tenant_setup["owner_a"]
        editor_a = tenant_setup["editor_a"]
        author_a1 = tenant_setup["author_a1"]
        cat_a = tenant_setup["cat_a"]
        tag_a1 = tenant_setup["tag_a1"]
        tag_a2 = tenant_setup["tag_a2"]

        with tenant_context(pub_a.id):
            author_draft = Post.objects.create(
                tenant=pub_a,
                author=author_a1,
                title="Author Draft Post",
                status=Post.Status.DRAFT,
            )

        api_client.force_authenticate(user=editor_a)

        create_res = api_client.post(
            POSTS_URL,
            {
                "title": "Scaling Multi-Tenant Postgres",
                "excerpt": "Deep dive into RLS.",
                "category_id": str(cat_a.id),
                "tag_ids": [str(tag_a1.id), str(tag_a2.id)],
                "content_json": {
                    "type": "doc",
                    "content": [],
                },
                "content_html": "<p>Hello <strong>RLS</strong></p>",
                "status": "published",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert create_res.status_code == status.HTTP_201_CREATED
        assert create_res.data["status"] == "published"
        assert create_res.data["published_at"] is not None
        assert create_res.data["author"]["email"] == editor_a.email
        assert create_res.data["category"]["slug"] == "engineering"
        assert [t["slug"] for t in create_res.data["tags"]] == [
            "django",
            "postgres",
        ]

        future_dt = (
            timezone.now() + timedelta(days=3)
        ).isoformat()

        sched_res = api_client.post(
            POSTS_URL,
            {
                "title": "Scheduled Release Notes",
                "status": "published",
                "published_at": future_dt,
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert sched_res.status_code == status.HTTP_201_CREATED
        assert sched_res.data["published_at"] is not None

        revert_res = api_client.patch(
            post_detail_url(sched_res.data["id"]),
            {"status": "draft"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert revert_res.status_code == status.HTTP_200_OK
        assert revert_res.data["status"] == "draft"
        assert revert_res.data["published_at"] is None

        api_client.force_authenticate(user=owner_a)

        patch_res = api_client.patch(
            post_detail_url(author_draft.id),
            {
                "title": "Updated by Owner",
                "category_id": str(cat_a.id),
                "tag_ids": [str(tag_a1.id)],
                "status": "archived",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert patch_res.status_code == status.HTTP_200_OK
        assert patch_res.data["title"] == "Updated by Owner"
        assert patch_res.data["status"] == "archived"

        del_res = api_client.delete(
            post_detail_url(create_res.data["id"]),
            **tenant_headers(pub_a.slug),
        )

        assert del_res.status_code == status.HTTP_204_NO_CONTENT

    def test_author_rbac_boundaries(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        editor_a = tenant_setup["editor_a"]
        author_a1 = tenant_setup["author_a1"]
        author_a2 = tenant_setup["author_a2"]

        api_client.force_authenticate(user=author_a1)

        res_pub = api_client.post(
            POSTS_URL,
            {
                "title": "Unauthorized Publish",
                "status": "published",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )
        assert res_pub.status_code == status.HTTP_403_FORBIDDEN

        res_arch = api_client.post(
            POSTS_URL,
            {
                "title": "Unauthorized Archive",
                "status": "archived",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )
        assert res_arch.status_code == status.HTTP_403_FORBIDDEN

        res_ts = api_client.post(
            POSTS_URL,
            {
                "title": "Unauthorized Timestamp",
                "status": "draft",
                "published_at": timezone.now().isoformat(),
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )
        assert res_ts.status_code == status.HTTP_403_FORBIDDEN

        res_draft = api_client.post(
            POSTS_URL,
            {
                "title": "My Valid Draft",
                "status": "draft",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )
        assert res_draft.status_code == status.HTTP_201_CREATED

        draft_id = res_draft.data["id"]

        res_edit = api_client.patch(
            post_detail_url(draft_id),
            {"title": "My Edited Draft"},
            format="json",
            **tenant_headers(pub_a.slug),
        )
        assert res_edit.status_code == status.HTTP_200_OK

        res_self_pub = api_client.patch(
            post_detail_url(draft_id),
            {"status": "published"},
            format="json",
            **tenant_headers(pub_a.slug),
        )
        assert res_self_pub.status_code == status.HTTP_403_FORBIDDEN

        api_client.force_authenticate(user=author_a2)

        assert api_client.patch(
            post_detail_url(draft_id),
            {"title": "Hijacked"},
            format="json",
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_403_FORBIDDEN

        assert api_client.delete(
            post_detail_url(draft_id),
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_403_FORBIDDEN

        api_client.force_authenticate(user=editor_a)

        pub_ok = api_client.patch(
            post_detail_url(draft_id),
            {"status": "published"},
            format="json",
            **tenant_headers(pub_a.slug),
        )
        assert pub_ok.status_code == status.HTTP_200_OK

        api_client.force_authenticate(user=author_a1)

        assert api_client.patch(
            post_detail_url(draft_id),
            {"title": "Post-Publish Edit"},
            format="json",
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_403_FORBIDDEN

        assert api_client.delete(
            post_detail_url(draft_id),
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_403_FORBIDDEN

        with tenant_context(pub_a.id):
            own_draft = Post.objects.create(
                tenant=pub_a,
                author=author_a1,
                title="Disposable Draft",
                status=Post.Status.DRAFT,
            )

        assert api_client.delete(
            post_detail_url(own_draft.id),
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_204_NO_CONTENT

    def test_author_cannot_set_published_at_on_patch(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        author = tenant_setup["author_a1"]

        with tenant_context(pub_a.id):
            post = Post.objects.create(
                tenant=pub_a,
                author=author,
                title="My Draft",
                status=Post.Status.DRAFT,
            )

        api_client.force_authenticate(user=author)

        response = api_client.patch(
            post_detail_url(post.id),
            {
                "published_at": timezone.now().isoformat(),
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_unauthenticated_access_rejected(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        owner_a = tenant_setup["owner_a"]

        with tenant_context(pub_a.id):
            post = Post.objects.create(
                tenant=pub_a,
                author=owner_a,
                title="Protected Post",
                status=Post.Status.DRAFT,
            )

        assert api_client.get(
            POSTS_URL,
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_401_UNAUTHORIZED

        assert api_client.get(
            post_detail_url(post.id),
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_401_UNAUTHORIZED

        assert api_client.post(
            POSTS_URL,
            {"title": "Anon Post"},
            format="json",
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_401_UNAUTHORIZED

        assert api_client.patch(
            post_detail_url(post.id),
            {"title": "Anon Edit"},
            format="json",
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_401_UNAUTHORIZED

        assert api_client.delete(
            post_detail_url(post.id),
            **tenant_headers(pub_a.slug),
        ).status_code == status.HTTP_401_UNAUTHORIZED

    def test_tenant_header_validation_and_membership_boundaries(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        owner_a = tenant_setup["owner_a"]
        owner_b = tenant_setup["owner_b"]

        outsider = User.objects.create_user(
            email="outsider@example.com",
            password="Password123!",
            full_name="Outsider User",
        )

        api_client.force_authenticate(user=owner_a)

        res_missing = api_client.get(POSTS_URL)

        assert res_missing.status_code in {
            status.HTTP_400_BAD_REQUEST,
            status.HTTP_403_FORBIDDEN,
        }

        res_invalid = api_client.get(
            POSTS_URL,
            **tenant_headers("non-existent-pub-slug"),
        )

        assert res_invalid.status_code in {
            status.HTTP_403_FORBIDDEN,
            status.HTTP_404_NOT_FOUND,
        }

        api_client.force_authenticate(user=outsider)

        res_outsider = api_client.get(
            POSTS_URL,
            **tenant_headers(pub_a.slug),
        )

        assert res_outsider.status_code == status.HTTP_403_FORBIDDEN

        api_client.force_authenticate(user=owner_b)

        res_cross_tenant = api_client.get(
            POSTS_URL,
            **tenant_headers(pub_a.slug),
        )

        assert res_cross_tenant.status_code == status.HTTP_403_FORBIDDEN

        res_create = api_client.post(
            POSTS_URL,
            {"title": "Cross-Tenant Injection"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert res_create.status_code == status.HTTP_403_FORBIDDEN

    def test_cross_tenant_isolation_and_foreign_taxonomy_validation(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]
        owner_a = tenant_setup["owner_a"]
        owner_b = tenant_setup["owner_b"]
        cat_b = tenant_setup["cat_b"]
        tag_b = tenant_setup["tag_b"]

        with tenant_context(pub_b.id):
            post_b = Post.objects.create(
                tenant=pub_b,
                author=owner_b,
                title="Secret Tenant B Post",
                status=Post.Status.PUBLISHED,
                published_at=timezone.now(),
            )

        api_client.force_authenticate(user=owner_a)

        bad_cat = api_client.post(
            POSTS_URL,
            {
                "title": "Cross Tenant Cat",
                "category_id": str(cat_b.id),
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert bad_cat.status_code == status.HTTP_400_BAD_REQUEST

        bad_tag = api_client.post(
            POSTS_URL,
            {
                "title": "Cross Tenant Tag",
                "tag_ids": [str(tag_b.id)],
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert bad_tag.status_code == status.HTTP_400_BAD_REQUEST

        list_res = api_client.get(
            POSTS_URL,
            **tenant_headers(pub_a.slug),
        )

        assert list_res.status_code == status.HTTP_200_OK
        assert get_results(list_res) == []

        detail_res = api_client.get(
            post_detail_url(post_b.id),
            **tenant_headers(pub_a.slug),
        )

        assert detail_res.status_code == status.HTTP_404_NOT_FOUND

    def test_foreign_taxonomy_validation_on_patch(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        owner_a = tenant_setup["owner_a"]
        cat_b = tenant_setup["cat_b"]
        tag_b = tenant_setup["tag_b"]

        with tenant_context(pub_a.id):
            post = Post.objects.create(
                tenant=pub_a,
                author=owner_a,
                title="Tenant A Post",
                status=Post.Status.DRAFT,
            )

        api_client.force_authenticate(user=owner_a)

        bad_cat = api_client.patch(
            post_detail_url(post.id),
            {
                "category_id": str(cat_b.id),
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert bad_cat.status_code == status.HTTP_400_BAD_REQUEST

        bad_tag = api_client.patch(
            post_detail_url(post.id),
            {
                "tag_ids": [str(tag_b.id)],
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert bad_tag.status_code == status.HTTP_400_BAD_REQUEST

    def test_xss_sanitization_on_post_and_patch(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        editor_a = tenant_setup["editor_a"]

        api_client.force_authenticate(user=editor_a)

        dirty_html = (
            "<p>Safe paragraph</p>"
            '<script>alert("xss")</script>'
            '<img src="https://example.com" onerror="alert(1)">'
            '<a href="javascript:alert(2)">Bad Link</a>'
            '<a href="https://example.com" target="_blank">Safe Link</a>'
            '<iframe src="https://evil.com"></iframe>'
            "<style>body{display:none}</style>"
        )

        create_res = api_client.post(
            POSTS_URL,
            {
                "title": "XSS Test Post",
                "content_html": dirty_html,
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert create_res.status_code == status.HTTP_201_CREATED

        cleaned = create_res.data["content_html"]
        lower_cleaned = cleaned.lower()

        assert "<script" not in lower_cleaned
        assert "onerror" not in lower_cleaned
        assert "javascript:" not in lower_cleaned
        assert "<iframe" not in lower_cleaned
        assert "<style" not in lower_cleaned

        assert "<p>Safe paragraph</p>" in cleaned
        assert "Safe Link" in cleaned
        assert 'rel="noopener noreferrer nofollow"' in cleaned

        patch_res = api_client.patch(
            post_detail_url(create_res.data["id"]),
            {
                "content_html": (
                    '<p onclick="steal()">Updated</p>'
                    "<script>evil()</script>"
                )
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert patch_res.status_code == status.HTTP_200_OK

        patch_cleaned = patch_res.data["content_html"].lower()

        assert "<script" not in patch_cleaned
        assert "onclick" not in patch_cleaned
        assert "<p>updated</p>" in patch_cleaned


    def test_xss_sanitization_comprehensive_and_preserves_safe_formatting(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        editor_a = tenant_setup["editor_a"]

        api_client.force_authenticate(user=editor_a)

        dirty_html = (
            "<h2>Architecture Overview</h2>"
            "<p>Safe <strong>bold</strong>, <em>italic</em>, "
            "and <u>underlined</u> text.</p>"
            "<blockquote><p>Quoted insight</p></blockquote>"
            "<ul><li>Item one</li><li>Item two</li></ul>"
            '<pre class="language-python"><code class="language-python">'
            'print("hello")</code></pre>'
            '<table><thead><tr><th colspan="2">Header</th></tr></thead>'
            "<tbody><tr><td>Cell A</td><td>Cell B</td></tr></tbody>"
            "</table>"
            '<img src="https://cloudinary.com" alt="Diagram" '
            'width="800" height="450">'
            '<a href="https://example.com" target="_blank">'
            "External Docs</a>"
            '<script>alert("xss")</script>'
            '<svg onload="alert(1)"><circle r="10"/></svg>'
            '<img src="x" onerror="alert(2)" onload="alert(3)">'
            '<img src="javascript:alert(4)">'
            '<img src="data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==">'
            '<a href="javascript:alert(5)">JS Link</a>'
            '<a href="vbscript:msgbox(6)">VBS Link</a>'
            '<p onmouseover="steal()" onfocus="steal()" '
            'style="position:fixed;inset:0">Hover Trap</p>'
            '<iframe src="https://evil.com"></iframe>'
            '<object data="https://evil.com"></object>'
            "<style>body{display:none}</style>"
            "<!-- secret html comment -->"
        )

        create_res = api_client.post(
            POSTS_URL,
            {
                "title": "Comprehensive XSS & Formatting Test",
                "content_html": dirty_html,
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert create_res.status_code == status.HTTP_201_CREATED

        cleaned = create_res.data["content_html"]
        lower_cleaned = cleaned.lower()

        assert "<script" not in lower_cleaned
        assert "<svg" not in lower_cleaned
        assert "onload=" not in lower_cleaned
        assert "onerror=" not in lower_cleaned
        assert "onmouseover=" not in lower_cleaned
        assert "onfocus=" not in lower_cleaned
        assert "javascript:" not in lower_cleaned
        assert "vbscript:" not in lower_cleaned
        assert "data:text/html" not in lower_cleaned
        assert "<iframe" not in lower_cleaned
        assert "<object" not in lower_cleaned
        assert "<style" not in lower_cleaned
        assert "style=" not in lower_cleaned
        assert "secret html comment" not in lower_cleaned
        assert "<table" not in lower_cleaned

        assert "<h2>Architecture Overview</h2>" in cleaned
        assert "<strong>bold</strong>" in cleaned
        assert "<em>italic</em>" in cleaned
        assert "<u>underlined</u>" in cleaned
        assert "<blockquote><p>Quoted insight</p></blockquote>" in cleaned
        assert "<ul><li>Item one</li><li>Item two</li></ul>" in cleaned
        assert 'class="language-python"' in cleaned
        assert "Header" in cleaned
        assert "Cell A" in cleaned
        assert "Cell B" in cleaned
        assert 'alt="Diagram"' in cleaned
        assert 'rel="noopener noreferrer nofollow"' in cleaned

        patch_res = api_client.patch(
            post_detail_url(create_res.data["id"]),
            {
                "content_html": (
                    '<div onmouseover="evil()">'
                    "<svg/onload=alert(1)>"
                    "<p>Clean PATCH</p>"
                    "</div>"
                )
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert patch_res.status_code == status.HTTP_200_OK

        patch_cleaned = patch_res.data["content_html"].lower()

        assert "onmouseover=" not in patch_cleaned
        assert "<svg" not in patch_cleaned
        assert "<p>clean patch</p>" in patch_cleaned

    @pytest.mark.django_db(transaction=True)
    def test_scheduled_publishing_lazy_visibility(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        editor_a = tenant_setup["editor_a"]

        api_client.force_authenticate(user=editor_a)

        v_before = get_publication_cache_version(pub_a.id)
        future_time = timezone.now() + timedelta(hours=2)

        res = api_client.post(
            POSTS_URL,
            {
                "title": "Future Scheduled Article",
                "status": "published",
                "published_at": future_time.isoformat(),
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert res.status_code == status.HTTP_201_CREATED

        post_id = res.data["id"]

        assert get_publication_cache_version(pub_a.id) > v_before

        now_before = timezone.now()

        with tenant_context(pub_a.id):
            assert not Post.objects.filter(
                id=post_id,
                tenant=pub_a,
                status=Post.Status.PUBLISHED,
                published_at__lte=now_before,
            ).exists()

            Post.objects.filter(
                id=post_id,
                tenant=pub_a,
            ).update(
                published_at=timezone.now() - timedelta(minutes=1)
            )

            now_after = timezone.now()

            assert Post.objects.filter(
                id=post_id,
                tenant=pub_a,
                status=Post.Status.PUBLISHED,
                published_at__lte=now_after,
            ).exists()

    @pytest.mark.django_db(transaction=True)
    def test_cache_version_bump_on_publish_update_delete(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]
        editor_a = tenant_setup["editor_a"]

        api_client.force_authenticate(user=editor_a)

        v_a0 = get_publication_cache_version(pub_a.id)
        v_b0 = get_publication_cache_version(pub_b.id)

        draft_res = api_client.post(
            POSTS_URL,
            {
                "title": "Unpublished Draft",
                "status": "draft",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert draft_res.status_code == status.HTTP_201_CREATED
        assert get_publication_cache_version(pub_a.id) == v_a0

        create_res = api_client.post(
            POSTS_URL,
            {
                "title": "Cache Bump Post",
                "status": "published",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert create_res.status_code == status.HTTP_201_CREATED

        v_a1 = get_publication_cache_version(pub_a.id)

        assert v_a1 > v_a0
        assert get_publication_cache_version(pub_b.id) == v_b0

        post_id = create_res.data["id"]

        patch_res = api_client.patch(
            post_detail_url(post_id),
            {"title": "Cache Bump Post v2"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert patch_res.status_code == status.HTTP_200_OK

        v_a2 = get_publication_cache_version(pub_a.id)

        assert v_a2 > v_a1
        assert get_publication_cache_version(pub_b.id) == v_b0

        del_res = api_client.delete(
            post_detail_url(post_id),
            **tenant_headers(pub_a.slug),
        )

        assert del_res.status_code == status.HTTP_204_NO_CONTENT

        v_a3 = get_publication_cache_version(pub_a.id)

        assert v_a3 > v_a2
        assert get_publication_cache_version(pub_b.id) == v_b0

    @pytest.mark.django_db(transaction=True)
    def test_cache_invalidation_state_transitions(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]
        editor_a = tenant_setup["editor_a"]

        api_client.force_authenticate(user=editor_a)

        v_a0 = get_publication_cache_version(pub_a.id)
        v_b0 = get_publication_cache_version(pub_b.id)

        create_res = api_client.post(
            POSTS_URL,
            {
                "title": "Lifecycle Cache Post",
                "status": "draft",
            },
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert create_res.status_code == status.HTTP_201_CREATED

        post_id = create_res.data["id"]

        assert get_publication_cache_version(pub_a.id) == v_a0

        edit_draft_res = api_client.patch(
            post_detail_url(post_id),
            {"title": "Lifecycle Cache Post Draft v2"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert edit_draft_res.status_code == status.HTTP_200_OK
        assert get_publication_cache_version(pub_a.id) == v_a0

        pub_res = api_client.patch(
            post_detail_url(post_id),
            {"status": "published"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert pub_res.status_code == status.HTTP_200_OK

        v_a1 = get_publication_cache_version(pub_a.id)

        assert v_a1 > v_a0
        assert get_publication_cache_version(pub_b.id) == v_b0

        upd_pub_res = api_client.patch(
            post_detail_url(post_id),
            {"title": "Lifecycle Cache Post Live v2"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert upd_pub_res.status_code == status.HTTP_200_OK

        v_a2 = get_publication_cache_version(pub_a.id)

        assert v_a2 > v_a1

        to_draft_res = api_client.patch(
            post_detail_url(post_id),
            {"status": "draft"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert to_draft_res.status_code == status.HTTP_200_OK

        v_a3 = get_publication_cache_version(pub_a.id)

        assert v_a3 > v_a2

        republish_res = api_client.patch(
            post_detail_url(post_id),
            {"status": "published"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert republish_res.status_code == status.HTTP_200_OK

        v_a4 = get_publication_cache_version(pub_a.id)

        assert v_a4 > v_a3

        to_arch_res = api_client.patch(
            post_detail_url(post_id),
            {"status": "archived"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert to_arch_res.status_code == status.HTTP_200_OK

        v_a5 = get_publication_cache_version(pub_a.id)

        assert v_a5 > v_a4

        edit_arch_res = api_client.patch(
            post_detail_url(post_id),
            {"title": "Archived Title Edit"},
            format="json",
            **tenant_headers(pub_a.slug),
        )

        assert edit_arch_res.status_code == status.HTTP_200_OK

        assert get_publication_cache_version(pub_a.id) == v_a5
        assert get_publication_cache_version(pub_b.id) == v_b0

    def test_pagination_and_cross_tenant_isolation_across_pages(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]
        editor_a = tenant_setup["editor_a"]
        owner_b = tenant_setup["owner_b"]

        for i in range(5):
            with tenant_context(pub_a.id):
                Post.objects.create(
                    tenant=pub_a,
                    author=editor_a,
                    title=f"Tenant A Post {i}",
                    status=Post.Status.DRAFT,
                )

            with tenant_context(pub_b.id):
                Post.objects.create(
                    tenant=pub_b,
                    author=owner_b,
                    title=f"Tenant B Secret Post {i}",
                    status=Post.Status.PUBLISHED,
                    published_at=timezone.now(),
                )

        api_client.force_authenticate(user=editor_a)

        res_p1 = api_client.get(
            f"{POSTS_URL}?page=1&page_size=2",
            **tenant_headers(pub_a.slug),
        )

        assert res_p1.status_code == status.HTTP_200_OK

        if isinstance(res_p1.data, dict) and "results" in res_p1.data:
            assert res_p1.data["count"] == 5
            assert len(res_p1.data["results"]) <= 2
            assert res_p1.data["previous"] is None

            assert all(
                item["title"].startswith("Tenant A Post")
                for item in res_p1.data["results"]
            )

            if res_p1.data["next"] is not None:
                res_p2 = api_client.get(
                    f"{POSTS_URL}?page=2&page_size=2",
                    **tenant_headers(pub_a.slug),
                )

                assert res_p2.status_code == status.HTTP_200_OK
                assert res_p2.data["previous"] is not None

                assert all(
                    item["title"].startswith("Tenant A Post")
                    for item in res_p2.data["results"]
                )

                page1_ids = {
                    item["id"] for item in res_p1.data["results"]
                }
                page2_ids = {
                    item["id"] for item in res_p2.data["results"]
                }

                assert page1_ids.isdisjoint(page2_ids)

            res_invalid_page = api_client.get(
                f"{POSTS_URL}?page=999",
                **tenant_headers(pub_a.slug),
            )

            assert res_invalid_page.status_code == status.HTTP_404_NOT_FOUND

        else:
            assert len(res_p1.data) == 5

            assert all(
                item["title"].startswith("Tenant A Post")
                for item in res_p1.data
            )

    def test_list_filters(self, api_client, tenant_setup):
        pub_a = tenant_setup["pub_a"]
        editor_a = tenant_setup["editor_a"]
        author_a1 = tenant_setup["author_a1"]
        cat_a = tenant_setup["cat_a"]

        with tenant_context(pub_a.id):
            Post.objects.create(
                tenant=pub_a,
                author=editor_a,
                category=cat_a,
                title="Published Django Guide",
                excerpt="Learn ORM patterns",
                status=Post.Status.PUBLISHED,
                published_at=timezone.now(),
            )

            Post.objects.create(
                tenant=pub_a,
                author=editor_a,
                title="Scheduled Django Guide",
                status=Post.Status.PUBLISHED,
                published_at=timezone.now() + timedelta(days=1),
            )

            Post.objects.create(
                tenant=pub_a,
                author=author_a1,
                title="Draft React Notes",
                excerpt="Frontend setup",
                status=Post.Status.DRAFT,
            )

        api_client.force_authenticate(user=editor_a)

        res_status = api_client.get(
            f"{POSTS_URL}?status=published",
            **tenant_headers(pub_a.slug),
        )

        assert res_status.status_code == status.HTTP_200_OK

        items_status = get_results(res_status)

        assert len(items_status) == 1
        assert items_status[0]["title"] == "Published Django Guide"

        res_scheduled = api_client.get(
            f"{POSTS_URL}?status=scheduled",
            **tenant_headers(pub_a.slug),
        )

        assert res_scheduled.status_code == status.HTTP_200_OK
        items_scheduled = get_results(res_scheduled)
        assert len(items_scheduled) == 1
        assert items_scheduled[0]["title"] == "Scheduled Django Guide"

        res_cat = api_client.get(
            f"{POSTS_URL}?category={cat_a.slug}",
            **tenant_headers(pub_a.slug),
        )

        assert res_cat.status_code == status.HTTP_200_OK

        items_cat = get_results(res_cat)

        assert len(items_cat) == 1
        assert items_cat[0]["title"] == "Published Django Guide"

        res_me = api_client.get(
            f"{POSTS_URL}?author=me",
            **tenant_headers(pub_a.slug),
        )

        assert res_me.status_code == status.HTTP_200_OK

        items_me = get_results(res_me)

        assert len(items_me) == 2
        assert all(item["author"]["id"] == str(editor_a.id) for item in items_me)


        res_search = api_client.get(
            f"{POSTS_URL}?search=React",
            **tenant_headers(pub_a.slug),
        )

        assert res_search.status_code == status.HTTP_200_OK

        items_search = get_results(res_search)

        assert len(items_search) == 1
        assert items_search[0]["title"] == "Draft React Notes"


    def test_stats_returns_status_counts_for_active_publication(
        self, api_client, tenant_setup
    ):
        publication = tenant_setup["pub_a"]
        other_publication = tenant_setup["pub_b"]
        editor = tenant_setup["editor_a"]
        now = timezone.now()

        with tenant_context(publication.id):
            Post.objects.create(
                tenant=publication,
                author=editor,
                title="Draft Post",
                status=Post.Status.DRAFT,
            )
            Post.objects.create(
                tenant=publication,
                author=editor,
                title="Scheduled Post",
                status=Post.Status.PUBLISHED,
                published_at=now + timedelta(days=1),
            )
            Post.objects.create(
                tenant=publication,
                author=editor,
                title="Published Post",
                status=Post.Status.PUBLISHED,
                published_at=now - timedelta(days=1),
            )
            Post.objects.create(
                tenant=publication,
                author=editor,
                title="Archived Post",
                status=Post.Status.ARCHIVED,
            )

        with tenant_context(other_publication.id):
            Post.objects.create(
                tenant=other_publication,
                author=tenant_setup["owner_b"],
                title="Other Tenant Draft",
                status=Post.Status.DRAFT,
            )

        api_client.force_authenticate(user=editor)
        response = api_client.get(
            f"{POSTS_URL}stats/",
            **tenant_headers(publication.slug),
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.data == {
            "all": 4,
            "draft": 1,
            "scheduled": 1,
            "published": 1,
            "archived": 1,
        }

    def test_list_search_returns_empty_for_no_match(
        self, api_client, tenant_setup
    ):
        pub_a = tenant_setup["pub_a"]
        editor_a = tenant_setup["editor_a"]

        api_client.force_authenticate(user=editor_a)

        response = api_client.get(
            f"{POSTS_URL}?search=NonExistentKeyword123",
            **tenant_headers(pub_a.slug),
        )

        assert response.status_code == status.HTTP_200_OK
        assert get_results(response) == []
