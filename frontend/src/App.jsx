import { lazy, Suspense } from "react";
import {
  BrowserRouter,
  Link,
  Navigate,
  Route,
  Routes,
  useParams,
} from "react-router";

import { AuthProvider } from "./context/AuthContext";
import { useAuth } from "./context/AuthContextValue";
import { ActivePublicationProvider } from "./context/ActivePublicationContext";

import {
  ProtectedRoute,
  PublicOnlyRoute,
} from "./components/ProtectedRoute";

import { RoleGuard } from "./components/RoleGuard";
import { DashboardLayout } from "./components/DashboardLayout";

import { Login } from "./pages/dashboard/Login";
import { Register } from "./pages/dashboard/Register";
const DashboardOverview = lazy(() =>
  import("./pages/dashboard/DashboardOverview")
);
const PostsList = lazy(() =>
  import("./pages/dashboard/PostsList")
);
const PostEditor = lazy(() =>
  import("./pages/dashboard/PostEditor")
);

function RouteLoading() {
  return (
    <div
      className="flex min-h-screen items-center justify-center text-sm text-neutral-500"
      role="status"
    >
      Loading page...
    </div>
  );
}

function DashboardSectionPlaceholder({ title }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
      <h1 className="text-xl font-bold text-slate-900">{title}</h1>
      <p className="mt-1 text-sm text-slate-500">Coming soon.</p>
    </div>
  );
}

function PublicBlogPlaceholder() {
  const { slug, postSlug } = useParams();

  return (
    <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
      <div className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-8 text-center shadow-sm">
        <span className="rounded bg-indigo-50 px-2.5 py-1 font-mono text-xs tracking-wider text-indigo-600 uppercase">
          Public Reader View
        </span>

        <h1 className="mt-4 text-xl font-bold text-slate-900">
          {postSlug ? `Post: ${postSlug}` : `Publication: ${slug}`}
        </h1>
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
        <span className="font-mono text-xs tracking-wide text-[#57534E] uppercase">
          ERROR 404
        </span>

        <h1 className="font-serif text-2xl font-normal tracking-tight text-[#18181B]">
          Page not found
        </h1>

        <p className="text-sm leading-[21px] text-[#57534E]">
          The page or publication you're looking for doesn't exist or may have
          been moved.
        </p>

        <div className="pt-1">
          <Link
            to="/"
            className="inline-flex items-center justify-center rounded-md bg-[#18181B] px-4 py-2 text-[13px] font-medium text-white transition-colors hover:bg-[#141413] focus-visible:ring-1 focus-visible:ring-[#18181B] focus-visible:outline-none"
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
    <Suspense fallback={<RouteLoading />}>
      <Routes>
      <Route path="/" element={<Navigate to="/dashboard" replace />} />

      <Route element={<PublicOnlyRoute />}>
        <Route path="/login" element={<Login />} />
        <Route path="/register" element={<Register />} />
      </Route>

      <Route element={<ProtectedRoute />}>
        <Route
          element={
            <RoleGuard action="post:create" redirectTo="/dashboard" />
          }
        >
          <Route
            path="/dashboard/posts/new"
            element={<PostEditor />}
          />
        </Route>

        <Route
          path="/dashboard/posts/:postId/edit"
          element={<PostEditor />}
        />

        <Route path="/dashboard" element={<DashboardLayout />}>
          <Route index element={<DashboardOverview />} />

          <Route path="posts" element={<PostsList />} />

          <Route
            element={
              <RoleGuard action="team:view" redirectTo="/dashboard" />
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
                actions={["theme:update", "publication:update"]}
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

      <Route path="/blog/:slug" element={<PublicBlogPlaceholder />} />

      <Route
        path="/blog/:slug/:postSlug"
        element={<PublicBlogPlaceholder />}
      />

      <Route path="*" element={<NotFoundPage />} />
      </Routes>
    </Suspense>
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
