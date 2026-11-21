from django.core.exceptions import PermissionDenied


class TenantError(Exception):
    """Base exception for multi-tenant isolation errors."""


class NoActiveTenantError(TenantError):
    """
    Raised when a tenant-scoped operation (such as saving a TenantAwareModel)
    is attempted without an active tenant in the current execution context.
    """


class TenantMismatchError(TenantError, PermissionDenied):
    """
    Raised when code attempts to create or modify an object belonging to a
    different tenant than the currently active tenant context.
    """
