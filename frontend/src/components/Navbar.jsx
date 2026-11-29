
import { useState } from "react";
import {
  Link,
  NavLink,
  useNavigate,
} from "react-router";

import {
  Menu,
  X,
  LayoutDashboard,
  FileText,
  Users,
  Settings,
  Palette,
  LogOut,
  User,
  ChevronDown,
  ExternalLink,
  ShieldCheck,
  Plus,
  LoaderCircle,
  Building2,
} from "lucide-react";

import { useAuth } from "../context/AuthContext";
import { useActivePublication } from "../context/ActivePublicationContext";

export function Navbar() {
  const navigate = useNavigate();

  const { user, logout, isLoading: authLoading } = useAuth();

  const {
    publications = [],
    activePublication,
    activePublicationSlug,
    role,
    can,
    switchPublication,
    isLoading: publicationLoading,
  } = useActivePublication();

  const [mobileOpen, setMobileOpen] = useState(false);
  const [workspaceOpen, setWorkspaceOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [loggingOut, setLoggingOut] = useState(false);

  const isLoading = authLoading || publicationLoading;

  const userName =
    user?.full_name ||
    user?.name ||
    user?.email ||
    "User";

  const userEmail = user?.email || "";

  const initials = userName
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0].toUpperCase())
    .join("");

  const publicationName =
    activePublication?.name ||
    activePublication?.title ||
    activePublication?.slug ||
    "Workspace";

  const navigationItems = [
    {
      label: "Dashboard",
      path: "/dashboard",
      icon: LayoutDashboard,
      visible: true,
      end: true,
    },
    {
      label: "Posts",
      path: "/dashboard/posts",
      icon: FileText,
      visible: can?.("publication:view") === true,
    },
    {
      label: "Team",
      path: "/dashboard/team",
      icon: Users,
      visible: can?.("team:view") === true,
    },
    {
      label: "Appearance",
      path: "/dashboard/theme",
      icon: Palette,
      visible: can?.("theme:update") === true,
    },
    {
      label: "Settings",
      path: "/dashboard/settings",
      icon: Settings,
      visible: can?.("publication:update") === true,
    },
  ];

  const closeMenus = () => {
    setMobileOpen(false);
    setWorkspaceOpen(false);
    setProfileOpen(false);
  };

  const handleWorkspaceSwitch = (slug) => {
    try {
      switchPublication(slug);
      closeMenus();
    } catch (error) {
      console.error("Unable to switch publication:", error);
    }
  };

  const handleLogout = async () => {
    if (loggingOut) return;

    setLoggingOut(true);
    closeMenus();

    try {
      if (typeof logout === "function") {
        await logout();
      }

      navigate("/login", { replace: true });
    } catch (error) {
      console.error("Logout failed:", error);
    } finally {
      setLoggingOut(false);
    }
  };

  const navLinkClass = ({ isActive }) =>
    `flex items-center gap-2 rounded-md px-3 py-2 text-[13px] font-medium transition-colors ${
      isActive
        ? "bg-[#EAE8E3] text-[#141413]"
        : "text-[#6E6D68] hover:bg-[#F5F5F4] hover:text-[#141413]"
    }`;

  const renderNavigation = () =>
    navigationItems
      .filter((item) => item.visible)
      .map((item) => {
        const Icon = item.icon;

        return (
          <NavLink
            key={item.path}
            to={item.path}
            end={item.end}
            onClick={closeMenus}
            className={navLinkClass}
          >
            <Icon className="h-4 w-4 shrink-0" />
            {item.label}
          </NavLink>
        );
      });

  if (isLoading) {
    return (
      <header className="sticky top-0 z-50 h-14 border-b border-[#E7E5E4] bg-white">
        <div className="flex h-full items-center justify-between px-4 sm:px-6">
          <span className="text-sm font-semibold text-[#141413]">
            Publication
          </span>

          <LoaderCircle className="h-4 w-4 animate-spin text-[#6E6D68]" />
        </div>
      </header>
    );
  }

  return (
    <header className="sticky top-0 z-50 w-full border-b border-[#E7E5E4] bg-white">

      <div className="mx-auto flex h-14 max-w-screen-2xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">

        <div className="flex min-w-0 items-center gap-3">

          <button
            type="button"
            onClick={() => setMobileOpen((prev) => !prev)}
            aria-label="Toggle navigation menu"
            aria-expanded={mobileOpen}
            className="inline-flex items-center justify-center rounded-md p-1.5 text-[#6E6D68] transition hover:bg-[#F5F5F4] hover:text-[#141413] lg:hidden"
          >
            {mobileOpen ? (
              <X className="h-4 w-4" />
            ) : (
              <Menu className="h-4 w-4" />
            )}
          </button>

          <Link
            to="/dashboard"
            onClick={closeMenus}
            className="shrink-0 truncate text-sm font-semibold text-[#18181B] hover:text-[#6E6D68]"
          >
            {publicationName}
          </Link>

          {activePublicationSlug && (
            <span className="hidden max-w-48 truncate rounded-[5px] border border-[#E7E5E4] bg-[#F5F5F4] px-2 py-0.5 font-mono text-[11px] text-[#57534E] sm:inline-flex">
              /{activePublicationSlug}
            </span>
          )}

          <div className="relative hidden md:block">
            <button
              type="button"
              onClick={() => {
                setWorkspaceOpen((prev) => !prev);
                setProfileOpen(false);
              }}
              disabled={publications.length === 0}
              aria-expanded={workspaceOpen}
              aria-haspopup="menu"
              className="inline-flex items-center gap-1 rounded-md px-2 py-1.5 text-xs text-[#78716C] transition hover:bg-[#F5F5F4] hover:text-[#141413]"
            >
              <ChevronDown className="h-3.5 w-3.5" />
              Switch
            </button>

            {workspaceOpen && (
              <div
                role="menu"
                className="absolute left-0 top-full z-50 mt-2 w-64 overflow-hidden rounded-lg border border-[#E7E5E4] bg-white shadow-lg"
              >
                <div className="border-b border-[#E7E5E4] px-4 py-3">
                  <p className="font-mono text-[10px] uppercase tracking-wider text-[#78716C]">
                    Your publications
                  </p>
                </div>

                <div className="max-h-64 overflow-y-auto p-2">
                  {publications.map((publication) => {
                    const isActive =
                      publication.slug === activePublicationSlug;

                    return (
                      <button
                        key={publication.slug}
                        type="button"
                        role="menuitem"
                        onClick={() =>
                          handleWorkspaceSwitch(publication.slug)
                        }
                        className={`flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm transition ${
                          isActive
                            ? "bg-[#EAE8E3] text-[#141413]"
                            : "text-[#57534E] hover:bg-[#F5F5F4]"
                        }`}
                      >
                        <span className="truncate">
                          {publication.name ||
                            publication.title ||
                            publication.slug}
                        </span>

                        {isActive && (
                          <ShieldCheck className="h-4 w-4 shrink-0" />
                        )}
                      </button>
                    );
                  })}

                  {publications.length === 0 && (
                    <p className="px-3 py-4 text-center text-xs text-[#78716C]">
                      No publications available.
                    </p>
                  )}
                </div>

                <div className="border-t border-[#E7E5E4] p-2">
                  <Link
                    to="/dashboard/publications/create"
                    onClick={closeMenus}
                    className="flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium text-[#57534E] transition hover:bg-[#F5F5F4] hover:text-[#141413]"
                  >
                    <Plus className="h-4 w-4" />
                    Create publication
                  </Link>
                </div>
              </div>
            )}
          </div>
        </div>

        <nav
          aria-label="Main navigation"
          className="hidden items-center gap-1 lg:flex"
        >
          {renderNavigation()}
        </nav>

        <div className="flex shrink-0 items-center gap-2 sm:gap-3">

          {activePublicationSlug && (
            <a
              href={`/${activePublicationSlug}`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 rounded-md border border-[#E4E4E7] bg-white px-3 py-1.5 text-xs font-medium text-[#3F3F46] transition hover:bg-[#FAF9F7]"
            >
              <span>View Blog</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          )}

          <span className="hidden h-5 w-px bg-[#E7E5E4] sm:block" />

          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setProfileOpen((prev) => !prev);
                setWorkspaceOpen(false);
              }}
              aria-label="Open user menu"
              aria-expanded={profileOpen}
              aria-haspopup="menu"
              className="flex items-center gap-2 rounded-md p-1 transition hover:bg-[#F5F5F4]"
            >
              <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-[#18181B] text-[11px] font-medium text-white">
                {initials || "U"}
              </span>

              <span className="hidden flex-col text-left leading-tight md:flex">
                <span className="max-w-32 truncate text-xs font-medium text-[#18181B]">
                  {userName}
                </span>

                <span className="max-w-32 truncate text-[10px] text-[#78716C]">
                  {userEmail}
                </span>
              </span>

              <ChevronDown className="hidden h-3.5 w-3.5 text-[#78716C] xl:block" />
            </button>

            {profileOpen && (
              <div
                role="menu"
                className="absolute right-0 top-full z-50 mt-2 w-64 overflow-hidden rounded-lg border border-[#E7E5E4] bg-white shadow-lg"
              >
                <div className="border-b border-[#E7E5E4] px-4 py-4">
                  <p className="truncate text-sm font-semibold text-[#18181B]">
                    {userName}
                  </p>

                  <p className="mt-1 truncate text-xs text-[#78716C]">
                    {userEmail}
                  </p>

                  <span className="mt-3 inline-flex items-center gap-1 rounded-[4px] bg-[#F5F5F4] px-2 py-1 font-mono text-[10px] uppercase tracking-wide text-[#57534E]">
                    <ShieldCheck className="h-3 w-3" />
                    {role || "Member"}
                  </span>
                </div>

                <div className="p-2">
                  <Link
                    to="/dashboard/profile"
                    role="menuitem"
                    onClick={closeMenus}
                    className="flex items-center gap-3 rounded-md px-3 py-2 text-sm text-[#57534E] transition hover:bg-[#F5F5F4] hover:text-[#141413]"
                  >
                    <User className="h-4 w-4" />
                    My Profile
                  </Link>

                  <Link
                    to="/dashboard/settings"
                    role="menuitem"
                    onClick={closeMenus}
                    className="flex items-center gap-3 rounded-md px-3 py-2 text-sm text-[#57534E] transition hover:bg-[#F5F5F4] hover:text-[#141413]"
                  >
                    <Settings className="h-4 w-4" />
                    Settings
                  </Link>

                  <div className="my-2 border-t border-[#E7E5E4]" />

                  <button
                    type="button"
                    role="menuitem"
                    onClick={handleLogout}
                    disabled={loggingOut}
                    className="flex w-full items-center gap-3 rounded-md px-3 py-2 text-sm font-medium text-[#6E6D68] transition hover:bg-[#F5F5F4] hover:text-[#B83A2D] disabled:opacity-50"
                  >
                    {loggingOut ? (
                      <LoaderCircle className="h-4 w-4 animate-spin" />
                    ) : (
                      <LogOut className="h-4 w-4" />
                    )}

                    {loggingOut ? "Signing out..." : "Sign out"}
                  </button>
                </div>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={handleLogout}
            disabled={loggingOut}
            className="hidden items-center gap-1.5 rounded-md px-2 py-1.5 text-xs font-medium text-[#6E6D68] transition hover:bg-[#F5F5F4] hover:text-[#141413] sm:inline-flex"
          >
            {loggingOut ? (
              <LoaderCircle className="h-3.5 w-3.5 animate-spin" />
            ) : (
              <LogOut className="h-3.5 w-3.5" />
            )}

            <span>Sign out</span>
          </button>
        </div>
      </div>

      {mobileOpen && (
        <div className="border-t border-[#E7E5E4] bg-white px-4 py-4 lg:hidden">

          <div className="mb-4 md:hidden">
            <button
              type="button"
              onClick={() => setWorkspaceOpen((prev) => !prev)}
              className="flex w-full items-center justify-between rounded-md border border-[#E7E5E4] px-3 py-2.5 text-sm text-[#57534E]"
            >
              <span className="flex min-w-0 items-center gap-2">
                <Building2 className="h-4 w-4 shrink-0" />
                <span className="truncate">{publicationName}</span>
              </span>

              <ChevronDown className="h-4 w-4 shrink-0" />
            </button>

            {workspaceOpen && (
              <div className="mt-2 rounded-md border border-[#E7E5E4] p-2">
                {publications.map((publication) => (
                  <button
                    key={publication.slug}
                    type="button"
                    onClick={() =>
                      handleWorkspaceSwitch(publication.slug)
                    }
                    className="flex w-full items-center justify-between rounded-md px-3 py-2 text-left text-sm text-[#57534E] hover:bg-[#F5F5F4]"
                  >
                    <span className="truncate">
                      {publication.name ||
                        publication.title ||
                        publication.slug}
                    </span>

                    {publication.slug === activePublicationSlug && (
                      <ShieldCheck className="h-4 w-4 shrink-0" />
                    )}
                  </button>
                ))}

                <Link
                  to="/dashboard/publications/create"
                  onClick={closeMenus}
                  className="flex items-center gap-2 border-t border-[#E7E5E4] px-3 py-2 text-sm text-[#57534E]"
                >
                  <Plus className="h-4 w-4" />
                  Create publication
                </Link>
              </div>
            )}
          </div>

          <nav
            aria-label="Mobile navigation"
            className="flex flex-col gap-1"
          >
            {renderNavigation()}
          </nav>

          <div className="mt-4 border-t border-[#E7E5E4] pt-4">

            <div className="mb-3 flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-full bg-[#18181B] text-xs font-medium text-white">
                {initials || "U"}
              </span>

              <div className="min-w-0">
                <p className="truncate text-sm font-medium text-[#18181B]">
                  {userName}
                </p>

                <p className="truncate text-xs text-[#78716C]">
                  {userEmail}
                </p>
              </div>
            </div>

            <Link
              to="/dashboard/profile"
              onClick={closeMenus}
              className="flex items-center gap-2 rounded-md px-3 py-2 text-sm text-[#57534E] hover:bg-[#F5F5F4]"
            >
              <User className="h-4 w-4" />
              My Profile
            </Link>

            <button
              type="button"
              onClick={handleLogout}
              disabled={loggingOut}
              className="mt-1 flex w-full items-center gap-2 rounded-md px-3 py-2 text-sm font-medium text-[#B83A2D] hover:bg-[#FAF9F7] disabled:opacity-50"
            >
              {loggingOut ? (
                <LoaderCircle className="h-4 w-4 animate-spin" />
              ) : (
                <LogOut className="h-4 w-4" />
              )}

              {loggingOut ? "Signing out..." : "Sign out"}
            </button>
          </div>
        </div>
      )}
    </header>
  );
}

export default Navbar;
