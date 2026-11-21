from types import SimpleNamespace
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIRequestFactory

from accounts.models import Membership
from accounts.permissions import (
    HasTenantPermission,
    IsTenantMember,
    role_can,
)
from tenants.context import reset_current_tenant_id, set_current_tenant_id
from tenants.models import Publication

User = get_user_model()


class RolePermissionMatrixTests(SimpleTestCase):
    def test_owner_permissions(self):
        self.assertTrue(role_can(Membership.Role.OWNER, "publication.view"))
        self.assertTrue(role_can(Membership.Role.OWNER, "publication.update"))
        self.assertTrue(role_can(Membership.Role.OWNER, "publication.delete"))
        self.assertTrue(role_can(Membership.Role.OWNER, "member.invite"))
        self.assertTrue(role_can(Membership.Role.OWNER, "member.update_role"))
        self.assertTrue(role_can(Membership.Role.OWNER, "member.remove"))
        self.assertTrue(role_can(Membership.Role.OWNER, "post.publish"))
        self.assertTrue(role_can(Membership.Role.OWNER, "taxonomy.manage"))
        self.assertTrue(role_can(Membership.Role.OWNER, "media.upload"))

    def test_editor_permissions(self):
        self.assertFalse(role_can(Membership.Role.EDITOR, "publication.update"))
        self.assertFalse(role_can(Membership.Role.EDITOR, "publication.delete"))
        self.assertFalse(role_can(Membership.Role.EDITOR, "member.invite"))
        self.assertFalse(role_can(Membership.Role.EDITOR, "member.remove"))
        self.assertTrue(role_can(Membership.Role.EDITOR, "post.publish"))
        self.assertTrue(role_can(Membership.Role.EDITOR, "post.update_any"))
        self.assertTrue(role_can(Membership.Role.EDITOR, "post.delete_any"))
        self.assertTrue(role_can(Membership.Role.EDITOR, "taxonomy.manage"))
        self.assertTrue(role_can(Membership.Role.EDITOR, "media.upload"))

    def test_author_permissions(self):
        self.assertFalse(role_can(Membership.Role.AUTHOR, "publication.update"))
        self.assertFalse(role_can(Membership.Role.AUTHOR, "member.invite"))
        self.assertFalse(role_can(Membership.Role.AUTHOR, "post.publish"))
        self.assertFalse(role_can(Membership.Role.AUTHOR, "post.update_any"))
        self.assertFalse(role_can(Membership.Role.AUTHOR, "post.delete_any"))
        self.assertFalse(role_can(Membership.Role.AUTHOR, "taxonomy.manage"))
        self.assertTrue(role_can(Membership.Role.AUTHOR, "post.create"))
        self.assertTrue(role_can(Membership.Role.AUTHOR, "post.update_own"))
        self.assertTrue(role_can(Membership.Role.AUTHOR, "post.delete_own"))
        self.assertTrue(role_can(Membership.Role.AUTHOR, "media.upload"))

    def test_unknown_or_none_role_fails_closed(self):
        self.assertFalse(role_can(None, "publication.view"))
        self.assertFalse(role_can("", "publication.view"))
        self.assertFalse(role_can("superadmin", "publication.view"))


class HasTenantPermissionTests(TestCase):
    def setUp(self):
        self.factory = APIRequestFactory()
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
        self.author = User.objects.create_user(
            email="author@example.com",
            password="StrongPassword123!",
            full_name="Author User",
        )
        self.outsider = User.objects.create_user(
            email="outsider@example.com",
            password="StrongPassword123!",
            full_name="Outsider User",
        )

        self.pub = Publication.objects.create(name="Test Pub", owner=self.owner)
        Membership.objects.create(
            user=self.owner, publication=self.pub, role=Membership.Role.OWNER
        )
        Membership.objects.create(
            user=self.editor, publication=self.pub, role=Membership.Role.EDITOR
        )
        Membership.objects.create(
            user=self.author, publication=self.pub, role=Membership.Role.AUTHOR
        )

        self.token = set_current_tenant_id(self.pub.id)

    def tearDown(self):
        reset_current_tenant_id(self.token)

    def _make_request(self, user, method="GET"):
        req = getattr(self.factory, method.lower())("/")
        req.user = user
        return req

    def test_is_tenant_member(self):
        perm = IsTenantMember()
        self.assertTrue(perm.has_permission(self._make_request(self.author), None))
        self.assertFalse(perm.has_permission(self._make_request(self.outsider), None))

    def test_fails_closed_when_view_declares_no_action(self):
        perm = HasTenantPermission()
        view = SimpleNamespace()
        self.assertFalse(perm.has_permission(self._make_request(self.owner), view))

    def test_author_object_permission_own_draft_vs_published_and_others(self):
        perm = HasTenantPermission()
        view = SimpleNamespace(required_tenant_permission="post.update_own")

        own_draft = SimpleNamespace(author_id=self.author.id, status="draft")
        own_published = SimpleNamespace(author_id=self.author.id, status="published")
        others_draft = SimpleNamespace(author_id=uuid4(), status="draft")

        req_author = self._make_request(self.author, "PATCH")
        self.assertTrue(perm.has_object_permission(req_author, view, own_draft))
        self.assertFalse(perm.has_object_permission(req_author, view, own_published))
        self.assertFalse(perm.has_object_permission(req_author, view, others_draft))

        req_editor = self._make_request(self.editor, "PATCH")
        self.assertTrue(perm.has_object_permission(req_editor, view, others_draft))
        self.assertTrue(perm.has_object_permission(req_editor, view, own_published))

    def test_suspended_publication_denies_access(self):
        self.pub.is_active = False
        self.pub.save(update_fields=["is_active"])

        member_perm = IsTenantMember()
        action_perm = HasTenantPermission()
        view = SimpleNamespace(required_tenant_permission="publication.view")

        req_owner = self._make_request(self.owner, "GET")
        self.assertFalse(member_perm.has_permission(req_owner, view))
        self.assertFalse(action_perm.has_permission(req_owner, view))

    def test_tenant_permission_map_method_routing(self):
        perm = HasTenantPermission()
        view = SimpleNamespace(
            tenant_permission_map={
                "GET": "post.view",
                "POST": "post.publish",
            }
        )

        self.assertTrue(perm.has_permission(self._make_request(self.author, "GET"), view))
        self.assertFalse(perm.has_permission(self._make_request(self.author, "POST"), view))

        self.assertFalse(perm.has_permission(self._make_request(self.owner, "DELETE"), view))
