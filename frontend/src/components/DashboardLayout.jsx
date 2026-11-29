
import { useState } from 'react';
import { Link, NavLink, Outlet } from 'react-router';

import {
  AlertCircle,
  Building2,
  FileText,
  LoaderCircle,
  Palette,
  PenSquare,
  Plus,
  RefreshCw,
  Users,
  X,
  LogOut,
  Menu,
} from 'lucide-react';

import { useActivePublication } from '../context/ActivePublicationContext';

import { Navbar } from './Navbar';

import {
  CreatePublicationModal,
  WorkspaceSwitcher,
} from './WorkspaceSwitcher';

import { useAuth } from '../context/AuthContext';

export function DashboardLayout() {
  const {
    publications = [],
    activePublication,
    can,
    isLoading,
    isError,
    error,
    refreshPublications,
    createPublication,
    isCreatingPublication,
  } = useActivePublication();

  const { user, logout } = useAuth();

  const [isMobileSidebarOpen, setIsMobileSidebarOpen] =
    useState(false);

  const [isCreateModalOpen, setIsCreateModalOpen] =
    useState(false);


  const closeMobileSidebar = () => {
    setIsMobileSidebarOpen(false);
  };

  const openCreateModal = () => {
    closeMobileSidebar();
    setIsCreateModalOpen(true);
  };

  const handleSignOut = async () => {
    try {
      await logout();
    } catch (error) {
      console.error('Sign out failed:', error);
    }
  };


  const navItems = [
    {
      label: 'Dashboard',
      to: '/dashboard',
      icon: Building2,
      end: true,
      visible: true,
    },
    {
      label: 'New Post',
      to: '/dashboard/posts/new',
      icon: PenSquare,
      visible: can?.('post:create') === true,
    },
    {
      label: 'Posts',
      to: '/dashboard/posts',
      icon: FileText,
      visible: can?.('publication:view') === true,
    },
    {
      label: 'Team',
      to: '/dashboard/team',
      icon: Users,
      visible: can?.('team:view') === true,
    },
    {
      label: 'Theme & Settings',
      to: '/dashboard/settings',
      icon: Palette,
      visible:
        can?.('theme:update') === true ||
        can?.('publication:update') === true,
    },
  ].filter((item) => item.visible);


  const sidebarContent = (
    <div className="flex h-full flex-col justify-between bg-sidebar">

      <div className="flex flex-col gap-5 p-4">

        <div className="flex items-center justify-between px-2 pt-1">

          <Link
            to="/dashboard"
            onClick={closeMobileSidebar}
            className="font-display text-2xl tracking-tight text-ink-charcoal"
          >
            Galleonry
          </Link>

          <button
            type="button"
            onClick={closeMobileSidebar}
            className="rounded-nav p-1.5 text-ink-stone transition hover:bg-nav-active lg:hidden"
            aria-label="Close navigation"
          >
            <X size={18} strokeWidth={1.5} />
          </button>

        </div>

        <div className="workspace-switcher">
          <WorkspaceSwitcher />
        </div>

        <nav
          className="flex flex-col gap-1 pt-1"
          aria-label="Primary navigation"
        >

          {activePublication ? (
            navItems.map((item) => {
              const Icon = item.icon;

              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
                  onClick={closeMobileSidebar}
                  className={({ isActive }) =>
                    `flex items-center gap-3 rounded-nav px-3 py-2.5 text-[13px] transition-colors duration-150 ${
                      isActive
                        ? 'bg-nav-active font-medium text-ink-charcoal'
                        : 'text-ink-stone hover:bg-nav-active/70 hover:text-ink-charcoal'
                    }`
                  }
                >
                  <Icon
                    size={17}
                    strokeWidth={1.5}
                    className="shrink-0"
                  />

                  <span>{item.label}</span>

                </NavLink>
              );
            })
          ) : (
            <div className="px-3 py-3">

              <p className="text-[13px] leading-5 text-ink-muted">
                Select or create a publication to unlock
                workspace tools.
              </p>

              <button
                type="button"
                onClick={openCreateModal}
                className="mt-3 inline-flex items-center gap-2 text-[13px] font-medium text-ink-charcoal transition hover:underline"
              >
                <Plus size={15} />
                Create publication
              </button>

            </div>
          )}

        </nav>

      </div>

      <div className="flex flex-col gap-3 border-t border-border-stone p-4">

        <div className="flex flex-col px-2">

          <span className="truncate text-[13px] font-medium text-ink-charcoal">
            {user?.full_name ||
              user?.name ||
              user?.fullName ||
              user?.displayName ||
              user?.email?.split('@') ||
              'Account User'}
          </span>

          <span className="mt-0.5 truncate text-xs text-ink-stone">
            {user?.email || ''}
          </span>

        </div>

        <button
          type="button"
          onClick={handleSignOut}
          className="flex w-full items-center gap-2 rounded-nav px-2 py-2 text-[13px] text-ink-stone transition-colors hover:bg-nav-active hover:text-ink-charcoal"
        >
          <LogOut
            size={16}
            strokeWidth={1.5}
          />

          <span>Sign out</span>

        </button>

      </div>

    </div>
  );


  if (isLoading) {
    return (
      <main
        role="status"
        aria-live="polite"
        aria-label="Loading workspace"
        className="flex min-h-screen flex-col items-center justify-center bg-sidebar p-6"
      >
        <div className="flex flex-col items-center gap-4">

          <span className="font-display text-lg tracking-tight text-ink-charcoal">
            Galleonry
          </span>

          <svg
            className="h-5 w-5 animate-spin motion-reduce:animate-none"
            viewBox="0 0 20 20"
            fill="none"
            aria-hidden="true"
          >
            <circle
              cx="10"
              cy="10"
              r="8"
              stroke="#E7E5E4"
              strokeWidth="1.5"
            />

            <path
              d="M10 2a8 8 0 0 1 8 8"
              stroke="#18181B"
              strokeWidth="1.5"
              strokeLinecap="round"
            />
          </svg>

          <p className="font-body text-[15px] leading-[21px] text-ink-stone">
            Loading workspace…
          </p>

        </div>
      </main>
    );
  }


  if (isError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-canvas px-4">

        <div className="w-full max-w-md rounded-card border border-border-stone bg-onboarding-bg p-8 text-center">

          <AlertCircle
            size={30}
            strokeWidth={1.5}
            className="mx-auto text-tenant-accent"
          />

          <h1 className="mt-5 font-headline text-2xl text-ink-charcoal">
            Unable to load workspace
          </h1>

          <p className="mt-2 text-sm leading-6 text-ink-stone">
            {error?.message ||
              "We couldn't retrieve your publication information. Please try again."}
          </p>

          <button
            type="button"
            onClick={() => refreshPublications?.()}
            className="mt-6 inline-flex items-center gap-2 rounded-nav bg-ink-charcoal px-4 py-2.5 text-sm font-medium text-white transition hover:bg-ink-primary"
          >
            <RefreshCw size={15} />
            Retry
          </button>

        </div>

      </div>
    );
  }


  return (
    <div className="min-h-screen bg-canvas text-ink-charcoal">

      <aside className="fixed inset-y-0 left-0 z-30 hidden w-60 border-r border-border-stone lg:flex lg:flex-col">
        {sidebarContent}
      </aside>

      {isMobileSidebarOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">

          <button
            type="button"
            onClick={closeMobileSidebar}
            className="fixed inset-0 bg-ink-charcoal/20"
            aria-label="Close navigation menu"
          />

          <aside className="relative z-10 h-full w-60 max-w-[85vw] border-r border-border-stone shadow-xl">
            {sidebarContent}
          </aside>

        </div>
      )}

      <div className="flex min-h-screen min-w-0 flex-col lg:pl-60">

        <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-border-stone bg-canvas px-4 sm:px-6 lg:px-8">

          <div className="flex items-center gap-3">

            <button
              type="button"
              onClick={() => setIsMobileSidebarOpen(true)}
              className="rounded-nav p-1.5 text-ink-charcoal transition hover:bg-nav-active lg:hidden"
              aria-label="Open navigation menu"
            >
              <Menu size={19} strokeWidth={1.5} />
            </button>

            <h1 className="text-sm font-medium text-ink-charcoal">
              Dashboard
            </h1>

          </div>

          <button
            type="button"
            onClick={openCreateModal}
            className="rounded-nav border border-border-stone bg-canvas px-3 py-2 text-[13px] font-medium text-ink-charcoal transition hover:border-ink-charcoal"
          >
            New Publication
          </button>

        </header>

        <main
          id="main-content"
          className="flex flex-1 flex-col"
        >

          {publications.length === 0 ? (
            <EmptyWorkspaceState
              onCreateClick={openCreateModal}
            />
          ) : activePublication ? (
            <div className="mx-auto w-full max-w-6xl flex-1 px-4 py-6 sm:px-6 lg:px-8">
              <Outlet />
            </div>
          ) : (
            <div className="flex flex-1 items-center justify-center p-6">

              <section className="w-full max-w-[440px] rounded-card border border-border-stone bg-onboarding-bg p-6 sm:p-8">

                <h2 className="font-headline text-headline-md text-ink-charcoal">
                  Select a publication
                </h2>

                <p className="mt-3 text-sm leading-6 text-ink-stone">
                  Choose a publication from the workspace
                  switcher to continue.
                </p>

              </section>

            </div>
          )}

        </main>

        <footer className="border-t border-border-stone bg-canvas px-4 py-4 sm:px-6 lg:px-8">

          <div className="mx-auto flex max-w-6xl flex-col items-center justify-between gap-2 text-xs text-ink-muted sm:flex-row">

            <p>
              © {new Date().getFullYear()} Galleonry. All rights reserved.
            </p>

            {activePublication && (
              <p className="flex items-center gap-2">

                <Building2 size={14} />

                <span className="max-w-48 truncate">
                  {activePublication.name ||
                    activePublication.title ||
                    activePublication.slug}
                </span>

              </p>
            )}

          </div>

        </footer>

      </div>

      {isCreateModalOpen && (
        <CreatePublicationModal
          isSubmitting={isCreatingPublication}
          onClose={() => setIsCreateModalOpen(false)}
          onCreate={createPublication}
        />
      )}

    </div>
  );
}



function EmptyWorkspaceState({ onCreateClick }) {
  return (
    <div className="flex flex-1 items-center justify-center p-6">

      <section className="flex w-full max-w-[440px] flex-col gap-4 rounded-card border border-border-stone bg-onboarding-bg p-6 sm:p-8">

        <h2 className="font-headline text-headline-md tracking-tight text-ink-charcoal">
          Create your first publication
        </h2>

        <p className="text-sm leading-[21px] text-ink-stone">
          Set up a publication space to start drafting articles,
          inviting editors, and customizing your blog theme.
        </p>

        <div className="flex flex-wrap items-center gap-4 pt-1">

          <button
            type="button"
            onClick={onCreateClick}
            className="inline-flex items-center gap-2 rounded-nav bg-ink-charcoal px-4 py-2.5 text-[13px] font-medium text-white transition hover:bg-ink-primary"
          >
            <Plus size={15} />
            New Publication
          </button>

        </div>

      </section>

    </div>
  );
}

export default DashboardLayout;
