import {
  Navigate,
  Outlet,
  useLocation,
} from "react-router";

import { Loader2 } from "lucide-react";

import { useAuth } from "../context/AuthContextValue";
import { useActivePublication } from "../context/ActivePublicationContextValue";

function LoadingScreen({
  message = "Loading workspace...",
}) {
  return (
    <div
      className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[#F7F6F2] text-stone-600"
      role="status"
      aria-live="polite"
    >
      <Loader2 className="h-7 w-7 animate-spin text-stone-800" />
      <p className="text-sm font-medium">{message}</p>
    </div>
  );
}

export function ProtectedRoute({
  children,
  roles = [],
  permissions = [],
  requirePublication = false,
  redirectTo = "/login",
  unauthorizedTo = "/unauthorized",
}) {
  const location = useLocation();

  const {
    user,
    isAuthenticated,
    isLoading: isAuthLoading,
  } = useAuth();

  const {
    activePublication,
    role,
    can,
    isLoading: isPublicationLoading,
  } = useActivePublication();

  if (isAuthLoading && !isAuthenticated) {
    return (
      <LoadingScreen message="Checking authentication..." />
    );
  }

  if (!isAuthenticated || !user) {
    return (
      <Navigate
        to={redirectTo}
        replace
        state={{ from: location }}
      />
    );
  }

  const needsPublicationCheck =
    requirePublication ||
    roles.length > 0 ||
    permissions.length > 0;

  if (needsPublicationCheck && isPublicationLoading) {
    return (
      <LoadingScreen message="Loading publication..." />
    );
  }

  if (requirePublication && !activePublication) {
    return (
      <Navigate
        to="/publications"
        replace
        state={{ from: location }}
      />
    );
  }

  if (roles.length > 0) {
    if (!activePublication || !roles.includes(role)) {
      return <Navigate to={unauthorizedTo} replace />;
    }
  }

  if (permissions.length > 0) {
    if (
      !activePublication ||
      !permissions.every((permission) => can(permission))
    ) {
      return <Navigate to={unauthorizedTo} replace />;
    }
  }

  return children ?? <Outlet />;
}

export function GuestOnlyRoute() {
  const { isAuthenticated, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading && !isAuthenticated) {
    return (
      <LoadingScreen message="Checking authentication..." />
    );
  }

  if (isAuthenticated) {
    const requestedPath = location.state?.from?.pathname;
    const redirectTo =
      requestedPath?.startsWith("/") &&
      !requestedPath.startsWith("//")
        ? requestedPath
        : "/dashboard";

    return <Navigate to={redirectTo} replace />;
  }

  return <Outlet />;
}

export const PublicOnlyRoute = GuestOnlyRoute;

export default ProtectedRoute;
