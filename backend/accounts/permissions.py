from rest_framework.permissions import BasePermission

from tenants.context import get_current_tenant_id
from .models import Membership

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
    - Enforces object ownership when an action ends with `_own`.
    - Restricts Authors to modifying/deleting only `draft` objects when `status` exists.
    """

    message = "You do not have permission to perform this action in this publication."

    def _get_required_action(self, request, view) -> str | None:
        permission_map = getattr(view, "tenant_permission_map", None)
        if permission_map is not None:
            return permission_map.get(request.method)
        return getattr(view, "required_tenant_permission", None)

    def has_permission(self, request, view) -> bool:
        role = _get_cached_request_role(request)
        if not role:
            return False

        required_action = self._get_required_action(request, view)
        if not required_action:
            return False

        return role_can(role, required_action)

    def has_object_permission(self, request, view, obj) -> bool:
        role = _get_cached_request_role(request)
        if not role:
            return False

        required_action = self._get_required_action(request, view)
        if not required_action or not role_can(role, required_action):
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
