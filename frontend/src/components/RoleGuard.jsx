import { LoaderCircle } from "lucide-react";
import { Navigate, Outlet } from "react-router";

import { useActivePublication } from "../context/ActivePublicationContextValue";


export function RoleGuard({
  action,
  actions = [],
  roles = [],
  resource = null,
  requireAll = true,
  fallback = null,
  redirectTo = null,
  showLoading = false,
  children,
}) {
  const {
    activePublication,
    role,
    can,
    isLoading,
    isError,
  } = useActivePublication();

  const safeActions = Array.isArray(actions) ? actions : [];
  const safeRoles = Array.isArray(roles) ? roles : [];

  const validAction =
    action === undefined ||
    action === null ||
    (typeof action === "string" && action.trim().length > 0);

  const validRequireAll = typeof requireAll === "boolean";

  if (isLoading) {
    return showLoading ? <LoadingState /> : fallback;
  }

  const handleUnauthorized = () =>
    redirectTo ? <Navigate to={redirectTo} replace /> : fallback;

  if (
    isError ||
    !activePublication ||
    typeof can !== "function" ||
    !validAction ||
    !validRequireAll
  ) {
    return handleUnauthorized();
  }

  if (
    safeRoles.length > 0 &&
    !safeRoles.includes(role)
  ) {
    return handleUnauthorized();
  }

  const requiredActions = [
    ...(action ? [action] : []),
    ...safeActions,
  ];

  if (requiredActions.length > 0) {
    const permissionResults = requiredActions.map(
      (permission) =>
        typeof permission === "string" &&
        Boolean(permission.trim()) &&
        can(permission, resource) === true
    );

    const hasPermission = requireAll
      ? permissionResults.every(Boolean)
      : permissionResults.some(Boolean);

    if (!hasPermission) {
      return handleUnauthorized();
    }
  }

  return children ?? <Outlet />;
}

function LoadingState() {
  return (
    <div
      className="flex items-center justify-center gap-2 p-4"
      role="status"
      aria-live="polite"
    >
      <LoaderCircle className="h-5 w-5 animate-spin text-stone-700" />

      <span className="text-sm text-stone-500">
        Checking permissions...
      </span>
    </div>
  );
}

export default RoleGuard;
