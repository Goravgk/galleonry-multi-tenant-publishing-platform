import { LoaderCircle } from "lucide-react";
import { Navigate, Outlet } from "react-router";

import { useActivePublication } from "../context/ActivePublicationContext";


export const ROLES = Object.freeze({
  OWNER: "Owner",
  EDITOR: "Editor",
  AUTHOR: "Author",
});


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
    let hasPermission = false;

    try {
      const permissionResults = requiredActions.map(
        (permission) => {
          if (
            typeof permission !== "string" ||
            !permission.trim()
          ) {
            return false;
          }

          return can(permission, resource) === true;
        }
      );

      hasPermission = requireAll
        ? permissionResults.every(Boolean)
        : permissionResults.some(Boolean);
    } catch {
      hasPermission = false;
    }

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
