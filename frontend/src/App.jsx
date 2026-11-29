import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useParams,
} from 'react-router';

import { AuthProvider, useAuth } from './context/AuthContext';


import {
  ActivePublicationProvider,
  useActivePublication,
} from './context/ActivePublicationContext';

import {
  ProtectedRoute,
  PublicOnlyRoute,
} from './components/ProtectedRoute';

import { RoleGuard } from './components/RoleGuard';
import { DashboardLayout } from './components/DashboardLayout';

import { Login } from './pages/dashboard/Login';
import { Register } from './pages/dashboard/Register';

function DashboardOverviewPlaceholder() {
  const { activePublication, role } = useActivePublication();

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h1 className="text-xl font-bold text-slate-900">
        {activePublication?.name ||
          activePublication?.title ||
          'Dashboard'}{' '}
        Overview
      </h1>

      <p className="mt-1 text-sm text-slate-500">
        Signed in as{' '}
        <span className="font-medium text-slate-800">
          {role || 'Member'}
        </span>
        . 
      </p>
    </div>
  );
}

function DashboardSectionPlaceholder({ title }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h1 className="text-xl font-bold text-slate-900">
        {title}
      </h1>

      <p className="mt-1 text-sm text-slate-500">
        .
      </p>
    </div>
  );
}

function PublicBlogPlaceholder() {
  const { slug, postSlug } = useParams();

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <span className="rounded bg-indigo-50 px-2.5 py-1 font-mono text-xs uppercase tracking-wider text-indigo-600">
          Public Reader View
        </span>

        <h1 className="mt-4 text-xl font-bold text-slate-900">
          {postSlug
            ? `Post: ${postSlug}`
            : `Publication: ${slug}`}
        </h1>

        <p className="mt-2 text-sm text-slate-500">
          .
        </p>
      </div>
    </div>
  );
}


function NotFoundPage() {
  const { user, isLoading } = useAuth();

  if (isLoading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#F6F5F2]">
        <div className="h-5 w-5 animate-spin rounded-full border-2 border-[#E5E5E3] border-t-[#18181B]" />
      </div>
    );
  }

  if (user) {
    return <Navigate to="/dashboard" replace />;
  }

  return (
    <main className="flex min-h-screen items-center justify-center overflow-x-hidden bg-[#F6F5F2] px-6 py-12">

      <div className="flex w-full max-w-[400px] flex-col items-start gap-3">

      
        <span className="font-mono text-xs uppercase tracking-wide text-[#57534E]">
          ERROR 404
        </span>

      
        <h1 className="font-serif text-2xl font-normal tracking-tight text-[#18181B]">
          Page not found
        </h1>

        <p className="text-sm leading-[21px] text-[#57534E]">
          The page or publication you're looking for doesn't exist or may have been moved.
        </p>

        <div className="pt-1">
          <Link
            to="/"
            className="inline-flex items-center justify-center rounded-md bg-[#18181B] px-4 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#141413] focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#18181B]"
          >
            Return to home
          </Link>
        </div>

      </div>
    </main>
  );
}

function AppRoutes() {
  return (
    <Routes>
      <Route
        path="/"
        element={<Navigate to="/dashboard" replace />}
      />

      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route
          path="/dashboard"
          element={<DashboardLayout />}
        >
          <Route
            index
            element={<DashboardOverviewPlaceholder />}
          />

          <Route
            path="posts"
            element={
              <DashboardSectionPlaceholder title="Posts" />
            }
          />

          <Route
            element={
              <RoleGuard
                action="post:create"
                redirectTo="/dashboard"
              />
            }
          >
            <Route
              path="posts/new"
              element={
                <DashboardSectionPlaceholder title="Post Editor" />
              }
            />

            <Route
              path="posts/:postId/edit"
              element={
                <DashboardSectionPlaceholder title="Edit Post" />
              }
            />
          </Route>

          <Route
            element={
              <RoleGuard
                action="team:view"
                redirectTo="/dashboard"
              />
            }
          >
            <Route
              path="team"
              element={
                <DashboardSectionPlaceholder title="Team Management" />
              }
            />
          </Route>

          <Route
            element={
              <RoleGuard
                actions={[
                  'theme:update',
                  'publication:update',
                ]}
                requireAll={false}
                redirectTo="/dashboard"
              />
            }
          >
            <Route
              path="settings"
              element={
                <DashboardSectionPlaceholder title="Theme & Settings" />
              }
            />
          </Route>
        </Route>
      </Route>

      <Route
        path="/blog/:slug"
        element={<PublicBlogPlaceholder />}
      />

      <Route
        path="/blog/:slug/:postSlug"
        element={<PublicBlogPlaceholder />}
      />

      <Route path="*" element={<NotFoundPage />} />
    </Routes>
  );
}

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ActivePublicationProvider>
          <AppRoutes />
        </ActivePublicationProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
