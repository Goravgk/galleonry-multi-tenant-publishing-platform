import pytest
from django.db import connection, transaction

from content.models import Category, Post, Tag
from tenants.context import reset_current_tenant_id, set_current_tenant_id


@pytest.mark.django_db
class TestLayer1OrmAndSanitization:
    def test_tenant_aware_manager_isolates_querysets(self, tenant_setup):
        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]
        post_a1 = tenant_setup["post_a1"]
        post_a2 = tenant_setup["post_a2"]
        post_b = tenant_setup["post_b"]

        token_a = set_current_tenant_id(pub_a.id)
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT set_config('app.current_tenant_id', %s, true);",
                        [str(pub_a.id)],
                    )
                tenant_a_ids = set(Post.objects.values_list("id", flat=True))
                assert tenant_a_ids == {post_a1.id, post_a2.id}
                assert post_b.id not in tenant_a_ids
        finally:
            reset_current_tenant_id(token_a)

        token_b = set_current_tenant_id(pub_b.id)
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT set_config('app.current_tenant_id', %s, true);",
                        [str(pub_b.id)],
                    )
                tenant_b_ids = set(Post.objects.values_list("id", flat=True))
                assert tenant_b_ids == {post_b.id}
                assert post_a1.id not in tenant_b_ids
        finally:
            reset_current_tenant_id(token_b)

    def test_tenant_aware_manager_fails_closed_without_tenant(self, tenant_setup):
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('app.current_tenant_id', '', true);")

            assert Post.objects.count() == 0
            assert Category.objects.count() == 0
            assert Tag.objects.count() == 0

    def test_post_save_strips_xss_via_nh3(self, tenant_setup):
        pub_a = tenant_setup["pub_a"]
        author_a1 = tenant_setup["author_a1"]

        malicious_html = (
            "<h2>Architecture Notes</h2>"
            '<p>Safe <strong>bold</strong> and <a href="https://example.com">link</a>.</p>'
            '<script>alert("xss")</script>'
            '<img src="broken.png" onerror="fetch(\'https://evil.test\')" />'
            '<a href="javascript:alert(1)">Click me</a>'
        )

        token_a = set_current_tenant_id(pub_a.id)
        try:
            with transaction.atomic():
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT set_config('app.current_tenant_id', %s, true);",
                        [str(pub_a.id)],
                    )
                post = Post.objects.create(
                    tenant=pub_a,
                    author=author_a1,
                    title="XSS Test Post",
                    slug="xss-test-post",
                    content_html=malicious_html,
                    status="draft",
                )
                post.refresh_from_db()
        finally:
            reset_current_tenant_id(token_a)

        assert "<script>" not in post.content_html
        assert "alert(" not in post.content_html
        assert "onerror" not in post.content_html
        assert "javascript:" not in post.content_html
        assert "<h2>Architecture Notes</h2>" in post.content_html
        assert "<strong>bold</strong>" in post.content_html
        assert 'href="https://example.com"' in post.content_html
