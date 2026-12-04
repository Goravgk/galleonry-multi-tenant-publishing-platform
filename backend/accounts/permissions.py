from rest_framework.permissions import BasePermission

from tenants.context import get_current_tenant_id
from .models import Membership

DEMO_EMAILS: frozenset[str] = frozenset(
    {
        "demo@example.com",
        "editor@example.com",
    }
)

DEMO_BLOCKED_ACTIONS: frozenset[str] = frozenset(
    {
        "publication.update",
        "publication.delete",
        "member.invite",
        "member.update_role",
        "member.remove",
        "post.delete_any",
        "post.delete_own",
        "media.delete",
    }
)

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    Membership.Role.OWNER: frozenset(
        {
            "publication.view",
            "publication.update",
            "publication.delete",
            "member.view",
            "member.invite",
            "member.update_role",
            "member.remove",
            "post.view",
            "post.create",
            "post.update_any",
            "post.update_own",
            "post.publish",
            "post.delete_any",
            "post.delete_own",
            "taxonomy.manage",
            "media.upload",
            "media.delete",
        }
    ),
    Membership.Role.EDITOR: frozenset(
        {
            "publication.view",
            "member.view",
            "post.view",
            "post.create",
            "post.update_any",
            "post.update_own",
            "post.publish",
            "post.delete_any",
            "post.delete_own",
            "taxonomy.manage",
            "media.upload",
            "media.delete",
        }
    ),
    Membership.Role.AUTHOR: frozenset(
        {
            "publication.view",
            "member.view",
            "post.view",
            "post.create",
            "post.update_own",
            "post.delete_own",
            "media.upload",
        }
    ),
}


def is_demo_user(user) -> bool:
    """Return True if `user` is one of the shared public portfolio demo accounts."""
    if not user or not getattr(user, "is_authenticated", False):
        return False
    return getattr(user, "email", "").strip().lower() in DEMO_EMAILS

def role_can(role: str | None, action: str) -> bool:
    """Return True if the given role is permitted to perform `action`."""
    if not role:
        return False
    return action in ROLE_PERMISSIONS.get(role, frozenset())


def get_user_role(user, publication_id) -> str | None:
    """Fetch a user's role for an active publication ID, or None if not a member."""
    if not user or not user.is_authenticated or not publication_id:
        return None
    return (
        Membership.objects.filter(
            user=user,
            publication_id=publication_id,
            publication__is_active=True,
        )
        .values_list("role", flat=True)
        .first()
    )


def _get_cached_request_role(request) -> str | None:
    """Resolve and cache the authenticated user's role for the active tenant."""
    if not request.user or not request.user.is_authenticated:
        return None

    tenant_id = get_current_tenant_id()
    if tenant_id is None:
        return None

    cached_tenant = getattr(request, "_cached_tenant_id", None)
    if cached_tenant != tenant_id:
        request._cached_tenant_id = tenant_id
        request._cached_tenant_role = get_user_role(request.user, tenant_id)

    return request._cached_tenant_role


class IsTenantMember(BasePermission):
    """Allows any active member (Owner, Editor, or Author) of the active tenant."""

    message = "You must be an active member of this publication."

    def has_permission(self, request, view) -> bool:
        return _get_cached_request_role(request) is not None


class HasTenantPermission(BasePermission):
    """
    DRF permission class for tenant-scoped views (where middleware has already
    resolved `get_current_tenant_id()`).

    - Fails closed if no action is declared on the view.
    - Blocks destructive/lockout actions for shared public demo accounts.
    - Enforces object ownership when an action ends with `_own`.
    - Restricts Authors to modifying/deleting only `draft` objects when `status` exists.
    """

    default_message = (
        "You do not have permission to perform this action in this publication."
    )
    demo_blocked_message = (
        "Destructive or administrative actions are disabled on public demo accounts."
    )

    def __init__(self):
        self.message = self.default_message

    def _get_required_action(self, request, view) -> str | None:
        permission_map = getattr(view, "tenant_permission_map", None)
        if permission_map is not None:
            return permission_map.get(request.method)
        return getattr(view, "required_tenant_permission", None)

    def _is_allowed(self, request, role: str | None, action: str | None) -> bool:
        if not role or not action:
            self.message = self.default_message
            return False

        if is_demo_user(request.user) and action in DEMO_BLOCKED_ACTIONS:
            self.message = self.demo_blocked_message
            return False

        if not role_can(role, action):
            self.message = self.default_message
            return False

        return True

    def has_permission(self, request, view) -> bool:
        role = _get_cached_request_role(request)
        required_action = self._get_required_action(request, view)
        return self._is_allowed(request, role, required_action)

    def has_object_permission(self, request, view, obj) -> bool:
        role = _get_cached_request_role(request)
        required_action = self._get_required_action(request, view)
        if not self._is_allowed(request, role, required_action):
            return False

        if required_action.endswith("_own"):
            any_action = f"{required_action[:-4]}_any"
            if role_can(role, any_action):
                return True

            owner_field = getattr(view, "ownership_field", "author_id")
            if getattr(obj, owner_field, None) != request.user.id:
                return False

            if role == Membership.Role.AUTHOR and hasattr(obj, "status"):
                return getattr(obj, "status", None) == "draft"

            return True

        return True
