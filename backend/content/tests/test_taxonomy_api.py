
import pytest

from django.contrib.auth import get_user_model
from django.core.cache import cache
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Membership
from tenants.cache import get_publication_cache_version
from tenants.models import Publication

User = get_user_model()


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def clear_locmem_cache():
    cache.clear()
    yield
    cache.clear()


@pytest.fixture
def tenant_setup(db):
    owner_a = User.objects.create_user(
        email="owner_a@example.com",
        password="Password123!",
        full_name="Owner Alpha",
    )
    editor_a = User.objects.create_user(
        email="editor_a@example.com",
        password="Password123!",
        full_name="Editor Alpha",
    )
    author_a = User.objects.create_user(
        email="author_a@example.com",
        password="Password123!",
        full_name="Author Alpha",
    )
    owner_b = User.objects.create_user(
        email="owner_b@example.com",
        password="Password123!",
        full_name="Owner Beta",
    )

    pub_a = Publication.objects.create(
        name="Publication Alpha",
        slug="pub-alpha",
        owner=owner_a,
    )
    pub_b = Publication.objects.create(
        name="Publication Beta",
        slug="pub-beta",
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
        user=author_a,
        publication=pub_a,
        role=Membership.Role.AUTHOR,
    )
    Membership.objects.create(
        user=owner_b,
        publication=pub_b,
        role=Membership.Role.OWNER,
    )

    return {
        "owner_a": owner_a,
        "editor_a": editor_a,
        "author_a": author_a,
        "owner_b": owner_b,
        "pub_a": pub_a,
        "pub_b": pub_b,
    }


def authenticate_tenant(client: APIClient, user, pub_slug: str) -> dict:
    client.force_authenticate(user=user)
    return {"HTTP_X_PUBLICATION_SLUG": pub_slug}


@pytest.mark.django_db
class TestTaxonomyRBAC:

    @pytest.mark.parametrize("actor_key", ["owner_a", "editor_a"])
    def test_owner_and_editor_can_crud_categories_and_tags(
        self, api_client, tenant_setup, actor_key
    ):
        user = tenant_setup[actor_key]
        headers = authenticate_tenant(api_client, user, "pub-alpha")

        # Create Category
        cat_create = api_client.post(
            "/api/content/categories/",
            {
                "name": "Backend Systems",
                "description": "Distributed architecture",
            },
            format="json",
            **headers,
        )

        assert cat_create.status_code == status.HTTP_201_CREATED
        assert cat_create.data["slug"] == "backend-systems"

        cat_id = cat_create.data["id"]

        # Update Category; preserve existing slug
        cat_patch = api_client.patch(
            f"/api/content/categories/{cat_id}/",
            {"name": "Systems Engineering"},
            format="json",
            **headers,
        )

        assert cat_patch.status_code == status.HTTP_200_OK
        assert cat_patch.data["name"] == "Systems Engineering"
        assert cat_patch.data["slug"] == "backend-systems"

        # Delete Category
        cat_delete = api_client.delete(
            f"/api/content/categories/{cat_id}/",
            **headers,
        )

        assert cat_delete.status_code == status.HTTP_204_NO_CONTENT

        # Create Tag
        tag_create = api_client.post(
            "/api/content/tags/",
            {"name": "PostgreSQL"},
            format="json",
            **headers,
        )

        assert tag_create.status_code == status.HTTP_201_CREATED
        assert tag_create.data["slug"] == "postgresql"

        tag_id = tag_create.data["id"]

        # Update Tag
        tag_patch = api_client.patch(
            f"/api/content/tags/{tag_id}/",
            {
                "name": "Postgres 16",
                "slug": "postgres-16",
            },
            format="json",
            **headers,
        )

        assert tag_patch.status_code == status.HTTP_200_OK
        assert tag_patch.data["slug"] == "postgres-16"

        # Delete Tag
        tag_delete = api_client.delete(
            f"/api/content/tags/{tag_id}/",
            **headers,
        )

        assert tag_delete.status_code == status.HTTP_204_NO_CONTENT

    def test_author_can_read_but_gets_403_on_mutations(
        self, api_client, tenant_setup
    ):
        owner_headers = authenticate_tenant(
            api_client,
            tenant_setup["owner_a"],
            "pub-alpha",
        )

        cat = api_client.post(
            "/api/content/categories/",
            {"name": "Announcements"},
            format="json",
            **owner_headers,
        ).data

        tag = api_client.post(
            "/api/content/tags/",
            {"name": "Changelog"},
            format="json",
            **owner_headers,
        ).data

        author_headers = authenticate_tenant(
            api_client,
            tenant_setup["author_a"],
            "pub-alpha",
        )

        # Read access
        assert api_client.get(
            "/api/content/categories/",
            **author_headers,
        ).status_code == status.HTTP_200_OK

        assert api_client.get(
            "/api/content/tags/",
            **author_headers,
        ).status_code == status.HTTP_200_OK

        # Category mutations forbidden
        assert api_client.post(
            "/api/content/categories/",
            {"name": "Unauthorized"},
            format="json",
            **author_headers,
        ).status_code == status.HTTP_403_FORBIDDEN

        assert api_client.patch(
            f"/api/content/categories/{cat['id']}/",
            {"name": "Edited"},
            format="json",
            **author_headers,
        ).status_code == status.HTTP_403_FORBIDDEN

        assert api_client.delete(
            f"/api/content/categories/{cat['id']}/",
            **author_headers,
        ).status_code == status.HTTP_403_FORBIDDEN

        # Tag mutations forbidden
        assert api_client.post(
            "/api/content/tags/",
            {"name": "UnauthorizedTag"},
            format="json",
            **author_headers,
        ).status_code == status.HTTP_403_FORBIDDEN

        assert api_client.patch(
            f"/api/content/tags/{tag['id']}/",
            {"name": "EditedTag"},
            format="json",
            **author_headers,
        ).status_code == status.HTTP_403_FORBIDDEN

        assert api_client.delete(
            f"/api/content/tags/{tag['id']}/",
            **author_headers,
        ).status_code == status.HTTP_403_FORBIDDEN

@pytest.mark.django_db
class TestTaxonomyUniqueness:

    def test_duplicates_rejected_in_same_tenant_but_allowed_across_tenants(
        self, api_client, tenant_setup
    ):
        headers_a = authenticate_tenant(
            api_client,
            tenant_setup["owner_a"],
            "pub-alpha",
        )

        # Create Category and Tag in Tenant A
        cat = api_client.post(
            "/api/content/categories/",
            {"name": "Security"},
            format="json",
            **headers_a,
        )

        assert cat.status_code == status.HTTP_201_CREATED

        tag = api_client.post(
            "/api/content/tags/",
            {"name": "Python"},
            format="json",
            **headers_a,
        )

        assert tag.status_code == status.HTTP_201_CREATED

        # Case-insensitive duplicate name
        dup_cat = api_client.post(
            "/api/content/categories/",
            {"name": "security"},
            format="json",
            **headers_a,
        )

        assert dup_cat.status_code == status.HTTP_400_BAD_REQUEST

        # Auto-generated slug collision
        slug_collision_cat = api_client.post(
            "/api/content/categories/",
            {"name": "Security!!!"},
            format="json",
            **headers_a,
        )

        assert slug_collision_cat.status_code == status.HTTP_400_BAD_REQUEST

        # Duplicate Tag name
        dup_tag = api_client.post(
            "/api/content/tags/",
            {"name": "python"},
            format="json",
            **headers_a,
        )

        assert dup_tag.status_code == status.HTTP_400_BAD_REQUEST

        # Switch active user to Owner B before posting to Tenant B
        headers_b = authenticate_tenant(
            api_client,
            tenant_setup["owner_b"],
            "pub-beta",
        )

        # Identical names allowed in Tenant B
        cat_b = api_client.post(
            "/api/content/categories/",
            {"name": "Security"},
            format="json",
            **headers_b,
        )

        assert cat_b.status_code == status.HTTP_201_CREATED

        tag_b = api_client.post(
            "/api/content/tags/",
            {"name": "Python"},
            format="json",
            **headers_b,
        )

        assert tag_b.status_code == status.HTTP_201_CREATED



@pytest.mark.django_db
class TestTaxonomyTenantIsolation:

    def test_tenant_a_never_sees_tenant_b_taxonomy(
        self, api_client, tenant_setup
    ):
        owner_a = tenant_setup["owner_a"]
        owner_b = tenant_setup["owner_b"]

        pub_a = tenant_setup["pub_a"]
        pub_b = tenant_setup["pub_b"]

        # Tenant B creates taxonomy
        headers_b = authenticate_tenant(
            api_client,
            owner_b,
            pub_b.slug,
        )

        cat_b = api_client.post(
            "/api/content/categories/",
            {"name": "Secret Category B"},
            format="json",
            **headers_b,
        )

        assert cat_b.status_code == status.HTTP_201_CREATED

        tag_b = api_client.post(
            "/api/content/tags/",
            {"name": "Secret Tag B"},
            format="json",
            **headers_b,
        )

        assert tag_b.status_code == status.HTTP_201_CREATED

        # Tenant A queries its own taxonomy
        headers_a = authenticate_tenant(
            api_client,
            owner_a,
            pub_a.slug,
        )

        cats_a = api_client.get(
            "/api/content/categories/",
            **headers_a,
        )

        tags_a = api_client.get(
            "/api/content/tags/",
            **headers_a,
        )

        assert cats_a.status_code == status.HTTP_200_OK
        assert tags_a.status_code == status.HTTP_200_OK

        assert cats_a.data == []
        assert tags_a.data == []

    def test_outsider_cannot_access_other_publication_taxonomy(
        self, api_client, tenant_setup
    ):
        outsider = tenant_setup["owner_b"]
        pub_a = tenant_setup["pub_a"]

        headers = authenticate_tenant(
            api_client,
            outsider,
            pub_a.slug,
        )

        response = api_client.get(
            "/api/content/categories/",
            **headers,
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

@pytest.mark.django_db(transaction=True)
class TestTaxonomyCacheInvalidation:

    def test_category_and_tag_mutations_bump_tenant_cache_version(
        self, api_client
    ):
        owner_a = User.objects.create_user(
            email="cache_a@example.com",
            password="Password123!",
            full_name="Cache Owner Alpha",
        )

        owner_b = User.objects.create_user(
            email="cache_b@example.com",
            password="Password123!",
            full_name="Cache Owner Beta",
        )

        pub_a = Publication.objects.create(
            name="Cache Alpha",
            slug="cache-alpha",
            owner=owner_a,
        )

        pub_b = Publication.objects.create(
            name="Cache Beta",
            slug="cache-beta",
            owner=owner_b,
        )

        Membership.objects.create(
            user=owner_a,
            publication=pub_a,
            role=Membership.Role.OWNER,
        )

        Membership.objects.create(
            user=owner_b,
            publication=pub_b,
            role=Membership.Role.OWNER,
        )

        headers_a = authenticate_tenant(
            api_client,
            owner_a,
            pub_a.slug,
        )

        v_a0 = get_publication_cache_version(pub_a.id)
        v_b0 = get_publication_cache_version(pub_b.id)

        # Create Category
        res = api_client.post(
            "/api/content/categories/",
            {"name": "Performance"},
            format="json",
            **headers_a,
        )

        assert res.status_code == status.HTTP_201_CREATED

        cat_id = res.data["id"]

        v_a1 = get_publication_cache_version(pub_a.id)

        assert v_a1 == v_a0 + 1
        assert get_publication_cache_version(pub_b.id) == v_b0

        # Update Category
        res = api_client.patch(
            f"/api/content/categories/{cat_id}/",
            {"description": "Updated description"},
            format="json",
            **headers_a,
        )

        assert res.status_code == status.HTTP_200_OK

        v_a2 = get_publication_cache_version(pub_a.id)

        assert v_a2 == v_a1 + 1

        # Delete Category
        res = api_client.delete(
            f"/api/content/categories/{cat_id}/",
            **headers_a,
        )

        assert res.status_code == status.HTTP_204_NO_CONTENT

        v_a3 = get_publication_cache_version(pub_a.id)

        assert v_a3 == v_a2 + 1

        # Create Tag
        res = api_client.post(
            "/api/content/tags/",
            {"name": "Django"},
            format="json",
            **headers_a,
        )

        assert res.status_code == status.HTTP_201_CREATED

        tag_id = res.data["id"]

        v_a4 = get_publication_cache_version(pub_a.id)

        assert v_a4 == v_a3 + 1

        # Update Tag
        res = api_client.patch(
            f"/api/content/tags/{tag_id}/",
            {"name": "Django REST Framework"},
            format="json",
            **headers_a,
        )

        assert res.status_code == status.HTTP_200_OK

        v_a5 = get_publication_cache_version(pub_a.id)

        assert v_a5 == v_a4 + 1

        # Delete Tag
        res = api_client.delete(
            f"/api/content/tags/{tag_id}/",
            **headers_a,
        )

        assert res.status_code == status.HTTP_204_NO_CONTENT

        v_a6 = get_publication_cache_version(pub_a.id)

        assert v_a6 == v_a5 + 1

        # Tenant B cache must remain unchanged
        assert get_publication_cache_version(pub_b.id) == v_b0