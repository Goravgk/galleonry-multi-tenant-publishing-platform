
import uuid
from unittest.mock import patch
from tenants.context import tenant_context

import cloudinary.utils
import pytest

from django.db import connection
from django.urls import reverse

from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Membership, User
from content.models import Media
from tenants.models import Publication
import cloudinary
from content.serializers import MediaSerializer



pytestmark = pytest.mark.django_db(transaction=False)


@pytest.fixture(autouse=True)
def reset_tenant_config():
    from django.db import connection

    def _clear_tenant():
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('app.current_tenant_id', '', false);")

    _clear_tenant()
    yield
    _clear_tenant()




@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture(autouse=True)
def cloudinary_settings(settings):

    settings.CLOUDINARY_CLOUD_NAME = "demo-cloud"
    settings.CLOUDINARY_API_KEY = "123456789012345"
    settings.CLOUDINARY_API_SECRET = "super-secret-key-for-testing"

    cloudinary.config(
        cloud_name=settings.CLOUDINARY_CLOUD_NAME,
        api_key=settings.CLOUDINARY_API_KEY,
        api_secret=settings.CLOUDINARY_API_SECRET,
    )

    return settings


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

    author_a = User.objects.create_user(
        email="author_a@example.com",
        password="Password123!",
        full_name="Author A",
    )

    owner_b = User.objects.create_user(
        email="owner_b@example.com",
        password="Password123!",
        full_name="Owner B",
    )

    pub_a = Publication.objects.create(
        name="Tech Chronicles",
        slug="tech-chronicles",
        owner=owner_a,
    )

    pub_b = Publication.objects.create(
        name="Design Weekly",
        slug="design-weekly",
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


def auth_headers(publication):
    return {
        "HTTP_X_PUBLICATION_SLUG": publication.slug,
    }


def media_signature_url():
    return reverse("content:media-signature")


def media_collection_url():
    return reverse("content:media-list-create")


def media_detail_url(media):
    return reverse(
        "content:media-detail",
        kwargs={"pk": media.id},
    )

def test_signature_generation_success_for_author(
    api_client,
    tenant_setup,
):
    publication = tenant_setup["pub_a"]
    author = tenant_setup["author_a"]

    api_client.force_authenticate(user=author)

    response = api_client.post(
        media_signature_url(),
        {"resource_type": "image"},
        format="json",
        **auth_headers(publication),
    )

    assert response.status_code == status.HTTP_200_OK

    assert response.data["cloud_name"] == "demo-cloud"
    assert response.data["api_key"] == "123456789012345"
    assert response.data["resource_type"] == "image"
    assert response.data["overwrite"] is False

    assert response.data["public_id"].startswith(
        f"publications/{publication.id}/"
    )

    assert "signature" in response.data
    assert "timestamp" in response.data


def test_invalid_resource_type_rejected(
    api_client,
    tenant_setup,
):
    api_client.force_authenticate(
        user=tenant_setup["author_a"]
    )

    response = api_client.post(
        media_signature_url(),
        {"resource_type": "video"},
        format="json",
        **auth_headers(tenant_setup["pub_a"]),
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_unauthenticated_user_cannot_sign(
    api_client,
    tenant_setup,
):
    response = api_client.post(
        media_signature_url(),
        {"resource_type": "image"},
        format="json",
        **auth_headers(tenant_setup["pub_a"]),
    )

    assert response.status_code in [
        status.HTTP_401_UNAUTHORIZED,
        status.HTTP_403_FORBIDDEN,
    ]


def test_signature_returns_503_without_credentials(
    api_client,
    tenant_setup,
    settings,
):
    import cloudinary

    settings.CLOUDINARY_CLOUD_NAME = ""
    settings.CLOUDINARY_API_KEY = ""
    settings.CLOUDINARY_API_SECRET = ""

    cloudinary.config(
        cloud_name=None,
        api_key=None,
        api_secret=None,
    )

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    response = api_client.post(
        media_signature_url(),
        {"resource_type": "image"},
        format="json",
        **auth_headers(tenant_setup["pub_a"]),
    )

    assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE


def test_author_cannot_sign_branding_upload(
    api_client,
    tenant_setup,
):
    api_client.force_authenticate(
        user=tenant_setup["author_a"]
    )

    response = api_client.post(
        media_signature_url(),
        {"folder_suffix": "branding"},
        format="json",
        **auth_headers(tenant_setup["pub_a"]),
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN


def test_owner_can_sign_branding_upload(
    api_client,
    tenant_setup,
):
    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    response = api_client.post(
        media_signature_url(),
        {"folder_suffix": "branding"},
        format="json",
        **auth_headers(tenant_setup["pub_a"]),
    )

    assert response.status_code == status.HTTP_200_OK

    assert response.data["folder"] == (
        f"publications/{tenant_setup['pub_a'].id}/branding"
    )

def test_signature_matches_cloudinary_signature(
    api_client,
    tenant_setup,
    cloudinary_settings,
):
    api_client.force_authenticate(
        user=tenant_setup["author_a"]
    )

    response = api_client.post(
        media_signature_url(),
        {"resource_type": "image"},
        format="json",
        **auth_headers(tenant_setup["pub_a"]),
    )

    assert response.status_code == status.HTTP_200_OK

    params_to_sign = {
        "timestamp": response.data["timestamp"],
        "public_id": response.data["public_id"],
        "overwrite": "false",
    }
    if response.data.get("folder"):
        params_to_sign["folder"] = response.data["folder"]

    expected_signature = cloudinary.utils.api_sign_request(
        params_to_sign,
        cloudinary_settings.CLOUDINARY_API_SECRET,
    )

    assert response.data["signature"] == expected_signature

@pytest.fixture
def cloudinary_asset():
    return {
        "public_id": "",
        "resource_type": "image",
        "type": "upload",
        "secure_url": (
            "https://res.cloudinary.com/"
            "demo/image/upload/test-image.jpg"
        ),
        "width": 1200,
        "height": 800,
        "bytes": 250000,
        "format": "jpg",
    }


def test_owner_can_confirm_valid_upload(
    api_client,
    tenant_setup,
    cloudinary_asset,
):
    from tenants.context import tenant_context

    publication = tenant_setup["pub_a"]
    owner = tenant_setup["owner_a"]

    public_id = (
        f"publications/{publication.id}/test-image"
    )

    asset = {
        **cloudinary_asset,
        "public_id": public_id,
    }

    api_client.force_authenticate(user=owner)

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        response = api_client.post(
            media_collection_url(),
            {
                "public_id": public_id,
                "alt_text": "Test image",
            },
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_201_CREATED

    with tenant_context(publication.id):
        media = Media.objects.get(
            tenant=publication,
            public_id=public_id,
        )

    assert media.uploaded_by == owner
    assert media.secure_url == asset["secure_url"]
    assert media.width == 1200
    assert media.height == 800
    assert media.bytes == 250000
    assert media.format == "jpg"
    assert media.alt_text == "Test image"

def test_author_can_confirm_valid_upload(
    api_client,
    tenant_setup,
    cloudinary_asset,
):
    from tenants.context import tenant_context

    publication = tenant_setup["pub_a"]
    author = tenant_setup["author_a"]

    public_id = (
        f"publications/{publication.id}/author-image"
    )

    asset = {
        **cloudinary_asset,
        "public_id": public_id,
    }

    api_client.force_authenticate(user=author)

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        response = api_client.post(
            media_collection_url(),
            {
                "public_id": public_id,
                "alt_text": "Author image",
            },
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_201_CREATED

    with tenant_context(publication.id):
        assert Media.objects.filter(
            tenant=publication,
            public_id=public_id,
        ).exists()


def test_cross_tenant_public_id_rejected(
    api_client,
    tenant_setup,
):
    publication_a = tenant_setup["pub_a"]
    publication_b = tenant_setup["pub_b"]

    foreign_public_id = (
        f"publications/{publication_b.id}/foreign-image"
    )

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    response = api_client.post(
        media_collection_url(),
        {"public_id": foreign_public_id},
        format="json",
        **auth_headers(publication_a),
    )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_unknown_cloudinary_asset_rejected(
    api_client,
    tenant_setup,
):
    publication = tenant_setup["pub_a"]

    public_id = (
        f"publications/{publication.id}/missing-image"
    )

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    with patch(
        "content.views_media.cloudinary.api.resource",
        side_effect=cloudinary.exceptions.NotFound(),
    ):
        response = api_client.post(
            media_collection_url(),
            {"public_id": public_id},
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_wrong_resource_type_rejected(
    api_client,
    tenant_setup,
    cloudinary_asset,
):
    publication = tenant_setup["pub_a"]

    public_id = (
        f"publications/{publication.id}/video"
    )

    asset = {
        **cloudinary_asset,
        "public_id": public_id,
        "resource_type": "video",
    }

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        response = api_client.post(
            media_collection_url(),
            {"public_id": public_id},
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_invalid_delivery_url_rejected(
    api_client,
    tenant_setup,
    cloudinary_asset,
):
    publication = tenant_setup["pub_a"]

    public_id = (
        f"publications/{publication.id}/invalid-url"
    )

    asset = {
        **cloudinary_asset,
        "public_id": public_id,
        "secure_url": "https://evil.example/image.jpg",
    }

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        response = api_client.post(
            media_collection_url(),
            {"public_id": public_id},
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_oversized_image_rejected(
    api_client,
    tenant_setup,
    cloudinary_asset,
):
    publication = tenant_setup["pub_a"]

    public_id = (
        f"publications/{publication.id}/large-image"
    )

    asset = {
        **cloudinary_asset,
        "public_id": public_id,
        "bytes": 10 * 1024 * 1024,
    }

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        response = api_client.post(
            media_collection_url(),
            {"public_id": public_id},
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST

    assert not Media.objects.filter(
        tenant=publication,
        public_id=public_id,
    ).exists()


def test_unsupported_format_rejected(
    api_client,
    tenant_setup,
    cloudinary_asset,
):
    publication = tenant_setup["pub_a"]

    public_id = (
        f"publications/{publication.id}/unsupported"
    )

    asset = {
        **cloudinary_asset,
        "public_id": public_id,
        "format": "svg",
    }

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        response = api_client.post(
            media_collection_url(),
            {"public_id": public_id},
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("secure_url", None),
        ("format", None),
        ("width", "1200"),
        ("height", True),
    ],
)
def test_malformed_cloudinary_metadata_is_rejected(
    api_client,
    tenant_setup,
    cloudinary_asset,
    field,
    value,
):
    publication = tenant_setup["pub_a"]
    public_id = f"publications/{publication.id}/malformed-metadata"
    asset = {
        **cloudinary_asset,
        "public_id": public_id,
        field: value,
    }

    api_client.force_authenticate(user=tenant_setup["owner_a"])

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        response = api_client.post(
            media_collection_url(),
            {"public_id": public_id},
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST



def test_duplicate_confirmation_does_not_duplicate_record(
    api_client,
    tenant_setup,
    cloudinary_asset,
):

    publication = tenant_setup["pub_a"]
    public_id = (
        f"publications/{publication.id}/duplicate-image"
    )

    asset = {
        **cloudinary_asset,
        "public_id": public_id,
    }

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=asset,
    ):
        first_response = api_client.post(
            media_collection_url(),
            {
                "public_id": public_id,
                "alt_text": "Image",
            },
            format="json",
            **auth_headers(publication),
        )

        second_response = api_client.post(
            media_collection_url(),
            {
                "public_id": public_id,
                "alt_text": "Image",
            },
            format="json",
            **auth_headers(publication),
        )

    assert first_response.status_code == status.HTTP_201_CREATED
    assert second_response.status_code == status.HTTP_200_OK

    with tenant_context(publication.id):
        assert Media.objects.filter(
            tenant=publication,
            public_id=public_id,
        ).count() == 1

def test_owner_can_list_publication_media(
    api_client,
    tenant_setup,
):

    publication = tenant_setup["pub_a"]
    owner = tenant_setup["owner_a"]

    with tenant_context(publication.id):
        media = Media.objects.create(
            tenant=publication,
            uploaded_by=owner,
            public_id=f"publications/{publication.id}/image",
            secure_url=(
                "https://res.cloudinary.com/"
                "demo/image/upload/image.jpg"
            ),
            resource_type="image",
            alt_text="Test image",
            width=1200,
            height=800,
            bytes=250000,
            format="jpg",
        )

    api_client.force_authenticate(user=owner)

    response = api_client.get(
        media_collection_url(),
        **auth_headers(publication),
    )

    assert response.status_code == status.HTTP_200_OK

    returned_items = (
        response.data["results"]
        if isinstance(response.data, dict)
        and "results" in response.data
        else response.data
    )

    assert len(returned_items) == 1
    assert str(returned_items[0]["id"]) == str(media.id)
    assert returned_items[0]["alt_text"] == "Test image"


def test_tenant_cannot_see_another_publications_media(
    api_client,
    tenant_setup,
):

    publication_a = tenant_setup["pub_a"]
    publication_b = tenant_setup["pub_b"]

    with tenant_context(publication_a.id):
        Media.objects.create(
            tenant=publication_a,
            uploaded_by=tenant_setup["owner_a"],
            public_id=f"publications/{publication_a.id}/image-a",
            secure_url="https://res.cloudinary.com/demo/image/upload/a.jpg",
        )

    with tenant_context(publication_b.id):
        Media.objects.create(
            tenant=publication_b,
            uploaded_by=tenant_setup["owner_b"],
            public_id=f"publications/{publication_b.id}/image-b",
            secure_url="https://res.cloudinary.com/demo/image/upload/b.jpg",
        )

    api_client.force_authenticate(
        user=tenant_setup["owner_b"]
    )

    response = api_client.get(
        media_collection_url(),
        **auth_headers(publication_b),
    )

    assert response.status_code == status.HTTP_200_OK

    returned_items = (
        response.data["results"]
        if isinstance(response.data, dict)
        and "results" in response.data
        else response.data
    )

    returned_public_ids = [
        item["public_id"] for item in returned_items
    ]

    assert f"publications/{publication_b.id}/image-b" in returned_public_ids
    assert f"publications/{publication_a.id}/image-a" not in returned_public_ids


def test_author_cannot_delete_media(
    api_client,
    tenant_setup,
):

    publication = tenant_setup["pub_a"]

    with tenant_context(publication.id):
        media = Media.objects.create(
            tenant=publication,
            uploaded_by=tenant_setup["owner_a"],
            public_id=f"publications/{publication.id}/image",
            secure_url="https://res.cloudinary.com/demo/image/upload/image.jpg",
        )

    api_client.force_authenticate(
        user=tenant_setup["author_a"]
    )

    response = api_client.delete(
        media_detail_url(media),
        **auth_headers(publication),
    )

    assert response.status_code == status.HTTP_403_FORBIDDEN

    with tenant_context(publication.id):
        assert Media.objects.filter(id=media.id).exists()


def test_editor_can_delete_media(
    api_client,
    tenant_setup,
):

    publication = tenant_setup["pub_a"]

    with tenant_context(publication.id):
        media = Media.objects.create(
            tenant=publication,
            uploaded_by=tenant_setup["owner_a"],
            public_id=f"publications/{publication.id}/image",
            secure_url="https://res.cloudinary.com/demo/image/upload/image.jpg",
            resource_type="image",
        )

    api_client.force_authenticate(
        user=tenant_setup["editor_a"]
    )

    with patch(
        "content.views_media.cloudinary.uploader.destroy",
        return_value={"result": "ok"},
    ) as mock_destroy:

        response = api_client.delete(
            media_detail_url(media),
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_204_NO_CONTENT

    with tenant_context(publication.id):
        assert not Media.objects.filter(id=media.id).exists()

    mock_destroy.assert_called_once_with(
        media.public_id,
        resource_type="image",
        type="upload",
        invalidate=True,
    )


def test_cloudinary_delete_failure_preserves_media_record(
    api_client,
    tenant_setup,
):
    publication = tenant_setup["pub_a"]

    with tenant_context(publication.id):
        media = Media.objects.create(
            tenant=publication,
            uploaded_by=tenant_setup["owner_a"],
            public_id=f"publications/{publication.id}/image",
            secure_url="https://res.cloudinary.com/demo/image/upload/image.jpg",
            resource_type="image",
        )

    api_client.force_authenticate(
        user=tenant_setup["editor_a"]
    )

    with patch(
        "content.views_media.cloudinary.uploader.destroy",
        side_effect=cloudinary.exceptions.Error("Cloudinary unavailable"),
    ):
        response = api_client.delete(
            media_detail_url(media),
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_502_BAD_GATEWAY

    with tenant_context(publication.id):
        assert Media.objects.filter(id=media.id).exists()


@pytest.mark.parametrize("resource", [None, []])
def test_non_object_cloudinary_metadata_is_rejected(
    api_client,
    tenant_setup,
    resource,
):
    publication = tenant_setup["pub_a"]
    public_id = f"publications/{publication.id}/invalid-metadata"

    api_client.force_authenticate(
        user=tenant_setup["owner_a"]
    )

    with patch(
        "content.views_media.cloudinary.api.resource",
        return_value=resource,
    ):
        response = api_client.post(
            media_collection_url(),
            {"public_id": public_id},
            format="json",
            **auth_headers(publication),
        )

    assert response.status_code == status.HTTP_400_BAD_REQUEST


def test_cross_tenant_media_delete_returns_404(
    api_client,
    tenant_setup,
):

    publication_a = tenant_setup["pub_a"]
    publication_b = tenant_setup["pub_b"]

    with tenant_context(publication_a.id):
        media = Media.objects.create(
            tenant=publication_a,
            uploaded_by=tenant_setup["owner_a"],
            public_id=f"publications/{publication_a.id}/image",
            secure_url="https://res.cloudinary.com/demo/image/upload/image.jpg",
        )

    api_client.force_authenticate(
        user=tenant_setup["owner_b"]
    )

    response = api_client.delete(
        media_detail_url(media),
        **auth_headers(publication_b),
    )

    assert response.status_code == status.HTTP_404_NOT_FOUND

    with tenant_context(publication_a.id):
        assert Media.objects.filter(id=media.id).exists()



def test_media_serializer_returns_uploaded_by_email(
    tenant_setup,
):

    publication = tenant_setup["pub_a"]
    owner = tenant_setup["owner_a"]

    with tenant_context(publication.id):
        media = Media.objects.create(
            tenant=publication,
            uploaded_by=owner,
            public_id=f"publications/{publication.id}/test",
            secure_url=(
                "https://res.cloudinary.com/"
                "demo/image/upload/test.jpg"
            ),
            alt_text="Test",
            width=100,
            height=100,
            bytes=1000,
            format="jpg",
        )

    serializer = MediaSerializer(media)

    assert "uploaded_by_email" in serializer.data
    assert serializer.data["uploaded_by_email"] == owner.email


def test_media_metadata_fields_are_read_only():

    read_only_fields = MediaSerializer.Meta.read_only_fields

    assert "public_id" in read_only_fields
    assert "secure_url" in read_only_fields
    assert "resource_type" in read_only_fields
    assert "width" in read_only_fields
    assert "height" in read_only_fields
    assert "bytes" in read_only_fields


@pytest.mark.django_db(transaction=True)
def test_postgres_rls_enforced_at_database_level(
    tenant_setup,
):

    publication_a = tenant_setup["pub_a"]
    publication_b = tenant_setup["pub_b"]

    with tenant_context(publication_a.id):
        Media.objects.create(
            tenant=publication_a,
            uploaded_by=tenant_setup["owner_a"],
            public_id=f"publications/{publication_a.id}/rls-a",
            secure_url="https://res.cloudinary.com/demo/image/upload/a.jpg",
        )

    with tenant_context(publication_b.id):
        Media.objects.create(
            tenant=publication_b,
            uploaded_by=tenant_setup["owner_b"],
            public_id=f"publications/{publication_b.id}/rls-b",
            secure_url="https://res.cloudinary.com/demo/image/upload/b.jpg",
        )

    with tenant_context(publication_a.id):
        with connection.cursor() as cursor:
            cursor.execute("SELECT tenant_id FROM content_media")
            visible_tenant_ids = [row[0] for row in cursor.fetchall()]

    assert visible_tenant_ids == [publication_a.id]
