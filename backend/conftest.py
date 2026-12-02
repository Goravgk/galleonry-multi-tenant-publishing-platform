import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.management import call_command
from django.db import connection, connections, transaction
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from accounts.models import Membership
from content.models import Category, Post, Tag
from tenants.context import reset_current_tenant_id, set_current_tenant_id
from tenants.models import Publication

User = get_user_model()


@pytest.fixture(autouse=True)
def clear_cache_between_tests():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture(autouse=True)
def fast_password_hasher(settings):
    """Use fast MD5 hashing during tests to avoid slow PBKDF2/Argon2 overhead."""
    settings.PASSWORD_HASHERS = [
        "django.contrib.auth.hashers.MD5PasswordHasher",
    ]


@pytest.fixture(scope="session")
def django_db_setup(request, django_db_blocker):
    """
    Creates and migrates test_postgres using the privileged 'migrations'
    role, then grants table/sequence permissions on test_postgres to app_user.
    Skips running migrations if the database already exists unless --create-db is passed.
    """
    orig_default_name = settings.DATABASES["default"]["NAME"]
    test_db_name = (
        orig_default_name
        if orig_default_name.startswith("test_")
        else f"test_{orig_default_name}"
    )
    create_db = request.config.getoption("--create-db")

    with django_db_blocker.unblock():
        settings.DATABASES["default"]["NAME"] = test_db_name
        settings.DATABASES["migrations"]["NAME"] = test_db_name

        connections["default"].close()
        connections["migrations"].close()

        connections["migrations"].creation.create_test_db(
            verbosity=1,
            autoclobber=True,
            keepdb=True,
        )

        connections["migrations"].close()
        connections["migrations"].settings_dict["NAME"] = test_db_name

        if create_db or not connections["migrations"].introspection.table_names():
            call_command("migrate", database="migrations", verbosity=0)

            with connections["migrations"].cursor() as cursor:
                cursor.execute("GRANT USAGE ON SCHEMA public TO app_user;")
                cursor.execute(
                    "GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON ALL TABLES IN SCHEMA public TO app_user;"
                )
                cursor.execute(
                    "GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO app_user;"
                )
                cursor.execute(
                    "ALTER DEFAULT PRIVILEGES IN SCHEMA public "
                    "GRANT SELECT, INSERT, UPDATE, DELETE, TRUNCATE ON TABLES TO app_user;"
                )

        connections["default"].close()
        connections["default"].settings_dict["NAME"] = test_db_name

        yield

        connections["default"].close()
        connections["migrations"].close()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def make_auth_headers():
    def _make(user, pub_slug=None):
        token = str(RefreshToken.for_user(user).access_token)
        headers = {"HTTP_AUTHORIZATION": f"Bearer {token}"}
        if pub_slug is not None:
            headers["HTTP_X_PUBLICATION_SLUG"] = pub_slug
        return headers

    return _make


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
    outsider = User.objects.create_user(
        email="outsider@example.com",
        password="Password123!",
        full_name="Outsider",
    )

    pub_a = Publication.objects.create(
        name="Alpha Tech Blog",
        slug="alpha-blog",
        owner=owner_a,
    )
    pub_b = Publication.objects.create(
        name="Beta Finance Blog",
        slug="beta-blog",
        owner=owner_b,
    )

    Membership.objects.create(
        user=owner_a, publication=pub_a, role=Membership.Role.OWNER
    )
    Membership.objects.create(
        user=editor_a, publication=pub_a, role=Membership.Role.EDITOR
    )
    Membership.objects.create(
        user=author_a1, publication=pub_a, role=Membership.Role.AUTHOR
    )
    Membership.objects.create(
        user=author_a2, publication=pub_a, role=Membership.Role.AUTHOR
    )
    Membership.objects.create(
        user=owner_b, publication=pub_b, role=Membership.Role.OWNER
    )

    token_a = set_current_tenant_id(pub_a.id)
    try:
        with transaction.atomic():
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT set_config('app.current_tenant_id', %s, true);",
                    [str(pub_a.id)],
                )

            cat_a = Category.objects.create(
                tenant=pub_a,
                name="Alpha Tech",
                slug="alpha-tech",
                description="Tech articles for Alpha",
            )
            tag_a = Tag.objects.create(
                tenant=pub_a,
                name="Python",
                slug="python",
            )
            post_a1 = Post.objects.create(
                tenant=pub_a,
                author=author_a1,
                category=cat_a,
                title="Alpha Author 1 Draft",
                slug="alpha-author-1-draft",
                content_html="<p>Author 1 content</p>",
                status="draft",
            )
            post_a2 = Post.objects.create(
                tenant=pub_a,
                author=author_a2,
                category=cat_a,
                title="Alpha Author 2 Draft",
                slug="alpha-author-2-draft",
                content_html="<p>Author 2 content</p>",
                status="draft",
            )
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

            cat_b = Category.objects.create(
                tenant=pub_b,
                name="Beta Finance",
                slug="beta-finance",
                description="Finance articles for Beta",
            )
            tag_b = Tag.objects.create(
                tenant=pub_b,
                name="Markets",
                slug="markets",
            )
            post_b = Post.objects.create(
                tenant=pub_b,
                author=owner_b,
                category=cat_b,
                title="Beta Secret Draft",
                slug="beta-secret-draft",
                content_html="<p>Beta content</p>",
                status="draft",
            )
    finally:
        reset_current_tenant_id(token_b)

    return {
        "owner_a": owner_a,
        "editor_a": editor_a,
        "author_a1": author_a1,
        "author_a2": author_a2,
        "owner_b": owner_b,
        "outsider": outsider,
        "pub_a": pub_a,
        "pub_b": pub_b,
        "cat_a": cat_a,
        "cat_b": cat_b,
        "tag_a": tag_a,
        "tag_b": tag_b,
        "post_a1": post_a1,
        "post_a2": post_a2,
        "post_b": post_b,
    }
