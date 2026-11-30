import unittest

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.db import connection
from django.test import TestCase
from rest_framework import status
from rest_framework.test import APIClient

from accounts.models import Membership
from tenants.context import get_current_tenant_id, tenant_context
from tenants.models import Publication

User = get_user_model()


class PublicationAndTenantTests(TestCase):
    def setUp(self):
        cache.clear()

        self.owner = User.objects.create_user(
            email="owner@example.com",
            password="StrongPassword123!",
            full_name="Owner User",
        )
        self.editor = User.objects.create_user(
            email="editor@example.com",
            password="StrongPassword123!",
            full_name="Editor User",
        )
        self.outsider = User.objects.create_user(
            email="outsider@example.com",
            password="StrongPassword123!",
            full_name="Outsider User",
        )
        self.client = APIClient()

    def test_create_publication_assigns_owner_and_auto_slug(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.post(
            "/api/publications/",
            {"name": "Engineering Weekly", "description": "Deep dives"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_201_CREATED)
        self.assertEqual(res.data["slug"], "engineering-weekly")
        self.assertEqual(res.data["role"], Membership.Role.OWNER)
        self.assertTrue(
            Membership.objects.filter(
                user=self.owner,
                publication_id=res.data["id"],
                role=Membership.Role.OWNER,
            ).exists()
        )

    def test_duplicate_name_auto_suffixes_slug(self):
        self.client.force_authenticate(user=self.owner)
        res1 = self.client.post(
            "/api/publications/", {"name": "Tech Dispatch"}, format="json"
        )
        res2 = self.client.post(
            "/api/publications/", {"name": "Tech Dispatch"}, format="json"
        )
        self.assertEqual(res1.data["slug"], "tech-dispatch")
        self.assertEqual(res2.data["slug"], "tech-dispatch-1")

    def test_reserved_slug_is_rejected(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.post(
            "/api/publications/",
            {"name": "Admin Portal", "slug": "admin"},
            format="json",
        )
        self.assertEqual(res.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("slug", res.data)

    def test_list_publications_returns_only_memberships(self):
        pub1 = Publication.objects.create(name="Pub One", owner=self.owner)
        Membership.objects.create(
            user=self.owner, publication=pub1, role=Membership.Role.OWNER
        )
        pub2 = Publication.objects.create(name="Pub Two", owner=self.outsider)
        Membership.objects.create(
            user=self.outsider, publication=pub2, role=Membership.Role.OWNER
        )

        self.client.force_authenticate(user=self.owner)
        res = self.client.get("/api/publications/")
        self.assertEqual(res.status_code, status.HTTP_200_OK)

        items = res.data["results"] if isinstance(res.data, dict) else res.data
        self.assertEqual(len(items), 1)
        first_item = next(iter(items))
        self.assertEqual(first_item["slug"], "pub-one")

    def test_patch_publication_permissions_and_immutable_slug(self):
        pub = Publication.objects.create(name="Core Blog", owner=self.owner)
        Membership.objects.create(
            user=self.owner, publication=pub, role=Membership.Role.OWNER
        )
        Membership.objects.create(
            user=self.editor, publication=pub, role=Membership.Role.EDITOR
        )

        self.client.force_authenticate(user=self.editor)
        res_editor = self.client.patch(
            f"/api/publications/{pub.slug}/",
            {"description": "Hacked"},
            format="json",
        )
        self.assertEqual(res_editor.status_code, status.HTTP_403_FORBIDDEN)

        self.client.force_authenticate(user=self.outsider)
        res_outsider = self.client.patch(
            f"/api/publications/{pub.slug}/",
            {"description": "Hacked"},
            format="json",
        )
        self.assertEqual(res_outsider.status_code, status.HTTP_404_NOT_FOUND)

        self.client.force_authenticate(user=self.owner)
        res_owner = self.client.patch(
            f"/api/publications/{pub.slug}/",
            {
                "slug": "new-slug",
                "theme_config": {
                    "accent_color": "#10b981",
                    "surface_tone": "warm-paper",
                    "font_pairing": "classic-mono",
                    "header_style": "left-aligned",
                },
            },
            format="json",
        )
        self.assertEqual(res_owner.status_code, status.HTTP_200_OK)
        self.assertEqual(res_owner.data["slug"], "core-blog")
        self.assertEqual(res_owner.data["theme_config"]["accent_color"], "#10b981")
        self.assertEqual(res_owner.data["theme_config"]["primary_color"], "#0f172a")
        self.assertEqual(
            res_owner.data["theme_config"]["surface_tone"], "warm-paper"
        )
        self.assertEqual(
            res_owner.data["theme_config"]["font_pairing"], "classic-mono"
        )
        self.assertEqual(
            res_owner.data["theme_config"]["header_style"], "left-aligned"
        )

    def test_invalid_theme_config_hex_or_font_rejected(self):
        pub = Publication.objects.create(name="Theme Pub", owner=self.owner)
        Membership.objects.create(
            user=self.owner, publication=pub, role=Membership.Role.OWNER
        )
        self.client.force_authenticate(user=self.owner)

        res_bad_color = self.client.patch(
            f"/api/publications/{pub.slug}/",
            {"theme_config": {"accent_color": "red; position:fixed"}},
            format="json",
        )
        self.assertEqual(res_bad_color.status_code, status.HTTP_400_BAD_REQUEST)

        res_bad_font = self.client.patch(
            f"/api/publications/{pub.slug}/",
            {"theme_config": {"heading_font": "Inter; </style><script>"}},
            format="json",
        )
        self.assertEqual(res_bad_font.status_code, status.HTTP_400_BAD_REQUEST)

        res_bad_layout = self.client.patch(
            f"/api/publications/{pub.slug}/",
            {"theme_config": {"header_style": "fixed; top:0"}},
            format="json",
        )
        self.assertEqual(res_bad_layout.status_code, status.HTTP_400_BAD_REQUEST)

    @unittest.skipUnless(connection.vendor == "postgresql", "PostgreSQL GUC required")
    def test_tenant_context_restores_on_exit_and_exception(self):
        pub = Publication.objects.create(name="Ctx Pub", owner=self.owner)
        self.assertIsNone(get_current_tenant_id())

        with self.assertRaises(RuntimeError):
            with tenant_context(pub.id):
                self.assertEqual(get_current_tenant_id(), pub.id)
                raise RuntimeError("Simulated failure inside tenant block")

        self.assertIsNone(get_current_tenant_id())
