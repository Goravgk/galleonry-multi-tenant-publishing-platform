
import { useEffect, useState } from "react";
import { Link } from "react-router";
import {
  useMutation,
  useQuery,
  useQueryClient,
  useQueries,
} from "@tanstack/react-query";

import {
  Search,
  Plus,
  FileText,
  Trash2,
  Edit3,
  LoaderCircle,
  AlertCircle,
  Send,
  Archive,
  ArrowUpRight,
} from "lucide-react";

import {
  listPosts,
  publishPost,
  deletePost,
  archivePost,
} from "../../api/posts";

import { useActivePublication } from "../../context/ActivePublicationContextValue";
import { getPostStatus } from "../../utils/postStatus";

const STATUS_TABS = [
  { label: "All", value: "" },
  { label: "Drafts", value: "draft" },
  { label: "Scheduled", value: "scheduled" },
  { label: "Published", value: "published" },
  { label: "Archived", value: "archived" },
];

const STATUS_STYLES = {
  draft: "bg-neutral-100 text-neutral-700",
  scheduled: "bg-blue-50 text-blue-700",
  published: "bg-emerald-50 text-emerald-700",
  archived: "bg-neutral-100 text-neutral-500",
};

const formatDate = (date) => {
  if (!date) return "—";

  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) {
    return "—";
  }

  return new Intl.DateTimeFormat("en-IN", {
    day: "numeric",
    month: "short",
    year: "numeric",
  }).format(parsedDate);
};

const getWordCount = (post) => {
  const content = post.content_html || post.content || "";
  if (typeof content !== "string") return 0;

  return content
    .replace(/<[^>]*>/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;
};

const getAuthorName = (post) => {
  return (
    post.author?.full_name ||
    post.author?.name ||
    post.author?.username ||
    post.author?.email ||
    post.author_name ||
    "Unknown author"
  );
};

const getCategoryName = (post) => {
  if (!post.category) {
    return post.category_name || "Uncategorized";
  }

  return typeof post.category === "string"
    ? post.category
    : post.category.name || "Uncategorized";
};

const getPostTimestamp = (post) => {
  return post.updated_at || post.published_at || post.created_at;
};

const getFriendlyError = () => {
  return "We couldn't fetch your posts right now. Please try again in a moment.";
};

export default function PostsList() {
  const queryClient = useQueryClient();

  const {
    activePublication,
    can,
  } = useActivePublication();

  const publicationSlug = activePublication?.slug;

  const [activeStatus, setActiveStatus] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [debouncedSearch, setDebouncedSearch] = useState("");
  const [page, setPage] = useState(1);
  const [actionError, setActionError] = useState("");
  const [sortOrder, setSortOrder] = useState("-updated_at");

  useEffect(() => {
    const timeoutId = setTimeout(() => {
      setDebouncedSearch(searchInput.trim());
      setPage(1);
    }, 400);

    return () => clearTimeout(timeoutId);
  }, [searchInput]);

  const {
    data: postsResponse,
    isLoading,
    isFetching,
    isError,
    refetch,
  } = useQuery({
    queryKey: [
      "posts",
      publicationSlug,
      activeStatus,
      debouncedSearch,
      page,
      sortOrder,
    ],

    queryFn: () =>
      listPosts({
        status: activeStatus || undefined,
        search: debouncedSearch || undefined,
        ordering: sortOrder,
        page,
      }),

    enabled: Boolean(publicationSlug),
    staleTime: 30 * 1000,
    retry: 1,
  });

  const posts = Array.isArray(postsResponse)
    ? postsResponse
    : postsResponse?.results ?? [];

  const totalPosts = postsResponse?.count ?? posts.length;

  const totalPages = Math.max(
    1,
    Math.ceil(totalPosts / 10)
  );

  const tabCountQueries = useQueries({
    queries: STATUS_TABS.map((tab) => ({
      queryKey: [
        "posts",
        publicationSlug,
        "tab-count",
        tab.value,
      ],

      queryFn: () =>
        listPosts({
          status: tab.value || undefined,
          page: 1,
        }),

      enabled: Boolean(publicationSlug),
      staleTime: 30 * 1000,
      retry: 1,
    })),
  });

  const tabCounts = STATUS_TABS.map((tab, index) => {
    const response = tabCountQueries[index]?.data;

    return {
      ...tab,
      count:
        response?.count ??
        (Array.isArray(response)
          ? response.length
          : response?.results?.length ?? null),
    };
  });

  const canPublish =
    typeof can === "function" &&
    can("post:publish") === true;

  const canArchive =
    typeof can === "function" &&
    can("post:archive") === true;

  const canCreate =
    typeof can === "function" &&
    can("post:create") === true;

  const canEditPost = (post) =>
    typeof can === "function" &&
    can("post:edit", post) === true;

  const canDeletePost = (post) =>
    typeof can === "function" &&
    (
      can("post:delete_any", post) === true ||
      can("post:delete_own", post) === true
    );

  const invalidatePosts = () => {
    queryClient.invalidateQueries({
      queryKey: ["posts", publicationSlug],
    });
  };

  const publishMutation = useMutation({
    mutationFn: (postId) => publishPost(postId),

    onSuccess: () => {
      setActionError("");
      invalidatePosts();
    },

    onError: () => {
      setActionError(
        "We couldn't publish this post. Please try again."
      );
    },
  });

  const archiveMutation = useMutation({
    mutationFn: (postId) => archivePost(postId),

    onSuccess: () => {
      setActionError("");
      invalidatePosts();
    },

    onError: () => {
      setActionError(
        "We couldn't archive this post. Please try again."
      );
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (postId) => deletePost(postId),

    onSuccess: () => {
      setActionError("");
      invalidatePosts();
    },

    onError: () => {
      setActionError(
        "We couldn't delete this post. Please try again."
      );
    },
  });

  const isMutating =
    publishMutation.isPending ||
    archiveMutation.isPending ||
    deleteMutation.isPending;

  const handleDelete = (post) => {
    const confirmed = window.confirm(
      `Delete "${post.title || "Untitled"}" permanently? This cannot be undone.`
    );

    if (confirmed) {
      deleteMutation.mutate(post.id);
    }
  };

  const handlePublish = (post) => {
    const confirmed = window.confirm(
      `Publish "${post.title || "Untitled"}"?`
    );

    if (confirmed) {
      publishMutation.mutate(post.id);
    }
  };

  const handleArchive = (post) => {
    const confirmed = window.confirm(
      `Archive "${post.title || "Untitled"}"?`
    );

    if (confirmed) {
      archiveMutation.mutate(post.id);
    }
  };

  if (!activePublication) {
    return (
      <div className="border border-neutral-200 bg-white p-8 text-center">
        <h2 className="font-display text-xl text-neutral-900">
          No publication selected
        </h2>

        <p className="mt-2 text-sm text-neutral-500">
          Select a publication to manage its posts.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto w-full max-w-7xl space-y-6">

      <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <h1 className="font-display text-3xl font-normal tracking-tight text-neutral-900">
            Posts
          </h1>

          <p className="mt-1 text-sm text-neutral-500">
            Create, manage, and publish your stories for{" "}
            <span className="font-medium text-neutral-700">
              {activePublication.name}
            </span>.
          </p>
        </div>

        {canCreate && (
          <Link
            to="/dashboard/posts/new"
            className="inline-flex items-center justify-center gap-2 rounded border border-neutral-900 bg-neutral-900 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-neutral-700"
          >
            <Plus size={16} />
            New Post
          </Link>
        )}
      </div>

      <div className="w-full border-b border-neutral-200">
        <div className="flex min-w-max items-center gap-6 overflow-x-auto">
          {tabCounts.map((tab) => (
            <button
              key={tab.value || "all"}
              type="button"
              onClick={() => {
                setActiveStatus(tab.value);
                setPage(1);
              }}
              className={`inline-flex items-center gap-2 border-b-2 px-1 pb-3 text-sm font-medium transition ${
                activeStatus === tab.value
                  ? "border-neutral-900 text-neutral-900"
                  : "border-transparent text-neutral-500 hover:text-neutral-900"
              }`}
            >
              <span>{tab.label}</span>

              {tab.count !== null && (
                <span className="font-mono text-xs tabular-nums text-neutral-400">
                  {tab.count}
                </span>
              )}
            </button>
          ))}
        </div>
      </div>

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="relative w-full sm:max-w-md">
          <Search
            size={16}
            className="absolute left-3 top-1/2 -translate-y-1/2 text-neutral-400"
          />

          <input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search posts..."
            className="w-full rounded border border-neutral-200 bg-white py-2.5 pl-9 pr-4 text-sm text-neutral-900 outline-none transition placeholder:text-neutral-400 focus:border-neutral-900"
          />
        </div>

        <div className="flex items-center gap-2">
          <label
            htmlFor="post-sort"
            className="whitespace-nowrap text-xs text-neutral-500"
          >
            Sorted by:
          </label>

          <select
            id="post-sort"
            value={sortOrder}
            onChange={(event) => {
              setSortOrder(event.target.value);
              setPage(1);
            }}
            className="rounded border border-neutral-200 bg-white px-3 py-2 text-sm text-neutral-700 outline-none focus:border-neutral-900"
          >
            <option value="-updated_at">
              Last Updated ↓
            </option>
            <option value="updated_at">
              Last Updated ↑
            </option>
            <option value="-created_at">
              Newest First
            </option>
            <option value="created_at">
              Oldest First
            </option>
            <option value="title">
              Title A–Z
            </option>
            <option value="-title">
              Title Z–A
            </option>
          </select>
        </div>
      </div>

      {actionError && (
        <div
          role="alert"
          className="flex items-center justify-between gap-4 border border-neutral-200 bg-white px-4 py-3"
        >
          <div className="flex items-center gap-2">
            <AlertCircle
              size={16}
              className="shrink-0 text-neutral-500"
            />

            <p className="text-sm text-neutral-700">
              {actionError}
            </p>
          </div>

          <button
            type="button"
            onClick={() => setActionError("")}
            className="shrink-0 text-xs font-medium text-neutral-500 underline underline-offset-4 hover:text-neutral-900"
          >
            Dismiss
          </button>
        </div>
      )}

      {isLoading && (
        <div className="w-full overflow-hidden border-y border-neutral-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left">
              <thead className="border-b border-neutral-200 bg-neutral-50">
                <tr>
                  {[
                    "Article",
                    "Status",
                    "Category",
                    "Author",
                    "Words",
                    "Updated",
                    "Actions",
                  ].map((heading) => (
                    <th
                      key={heading}
                      className={`px-5 py-3.5 text-xs font-medium uppercase tracking-wider text-neutral-500 ${
                        heading === "Words" ? "text-right tabular-nums" : ""
                      }`}
                    >
                      {heading}
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody className="divide-y divide-neutral-100">
                {[1, 2, 3, 4].map((row) => (
                  <tr key={row}>
                    <td className="px-5 py-5">
                      <div className="space-y-2">
                        <div className="h-3.5 w-44 animate-pulse rounded-sm bg-neutral-200" />
                        <div className="h-2.5 w-32 animate-pulse rounded-sm bg-neutral-100" />
                      </div>
                    </td>

                    <td className="px-5 py-5">
                      <div className="h-5 w-16 animate-pulse rounded-sm bg-neutral-100" />
                    </td>

                    <td className="px-5 py-5">
                      <div className="h-3 w-20 animate-pulse rounded-sm bg-neutral-100" />
                    </td>

                    <td className="px-5 py-5">
                      <div className="h-3 w-24 animate-pulse rounded-sm bg-neutral-100" />
                    </td>

                    <td className="px-5 py-5">
                      <div className="h-3 w-10 animate-pulse rounded-sm bg-neutral-100" />
                    </td>

                    <td className="px-5 py-5">
                      <div className="h-3 w-20 animate-pulse rounded-sm bg-neutral-100" />
                    </td>

                    <td className="px-5 py-5">
                      <div className="ml-auto h-7 w-16 animate-pulse rounded-sm bg-neutral-100" />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {!isLoading && isError && (
        <div className="flex min-h-56 flex-col items-center justify-center border border-neutral-200 bg-white px-6 py-10 text-center">
          <div className="mb-4 flex h-10 w-10 items-center justify-center rounded-full bg-neutral-100">
            <AlertCircle
              size={19}
              className="text-neutral-500"
            />
          </div>

          <h3 className="font-display text-xl text-neutral-900">
            Unable to load posts
          </h3>

          <p className="mt-2 max-w-sm text-sm text-neutral-500">
            {getFriendlyError()}
          </p>

          <button
            type="button"
            onClick={() => refetch()}
            disabled={isFetching}
            className="mt-5 inline-flex items-center gap-2 rounded border border-neutral-200 bg-white px-4 py-2 text-sm font-medium text-neutral-800 transition hover:border-neutral-900 disabled:opacity-50"
          >
            {isFetching && (
              <LoaderCircle
                size={14}
                className="animate-spin"
              />
            )}
            Try Again
          </button>
        </div>
      )}

      {!isLoading && !isError && posts.length === 0 && (
        <div className="flex min-h-72 flex-col items-center justify-center border border-dashed border-neutral-300 bg-white px-6 text-center">
          <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-full bg-neutral-100">
            <FileText
              size={23}
              className="text-neutral-500"
            />
          </div>

          <h3 className="font-display text-2xl font-normal text-neutral-900">
            {debouncedSearch
              ? "No matching posts"
              : activeStatus
                ? `No ${activeStatus.replace("_", " ")} posts`
                : "No posts yet"}
          </h3>

          <p className="mt-2 max-w-sm text-sm text-neutral-500">
            {debouncedSearch
              ? "Try a different search term."
              : "Start writing your first story and share it with your readers."}
          </p>

          {!debouncedSearch && canCreate && (
            <Link
              to="/dashboard/posts/new"
              className="mt-5 inline-flex items-center gap-2 rounded bg-neutral-900 px-4 py-2.5 text-sm font-medium text-white transition hover:bg-neutral-700"
            >
              <Plus size={16} />
              Create your first post
            </Link>
          )}
        </div>
      )}

      {!isLoading && !isError && posts.length > 0 && (
        <div className="overflow-hidden border-y border-neutral-200 bg-white">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[850px] text-left">

              <thead className="border-b border-neutral-200 bg-neutral-50">
                <tr>
                  <th className="px-5 py-3.5 text-xs font-medium uppercase tracking-wider text-neutral-500">
                    Article
                  </th>

                  <th className="px-5 py-3.5 text-xs font-medium uppercase tracking-wider text-neutral-500">
                    Status
                  </th>

                  <th className="px-5 py-3.5 text-xs font-medium uppercase tracking-wider text-neutral-500">
                    Category
                  </th>

                  <th className="px-5 py-3.5 text-xs font-medium uppercase tracking-wider text-neutral-500">
                    Author
                  </th>

                  <th className="px-5 py-3.5 text-right text-xs font-medium uppercase tracking-wider text-neutral-500 tabular-nums">
                    Words
                  </th>

                  <th className="px-5 py-3.5 text-xs font-medium uppercase tracking-wider text-neutral-500">
                    Updated
                  </th>

                  <th className="px-5 py-3.5 text-right text-xs font-medium uppercase tracking-wider text-neutral-500">
                    Actions
                  </th>
                </tr>
              </thead>

              <tbody className="divide-y divide-neutral-100">
                {posts.map((post) => {
                  const status = getPostStatus(post);
                  const canEdit = canEditPost(post);

                  return (
                    <tr
                      key={post.id}
                      className="transition hover:bg-neutral-50"
                    >
                      <td className="px-5 py-4">
                        <div className="max-w-xs">
                          <p className="truncate text-sm font-medium text-neutral-900">
                            {post.title || "Untitled"}
                          </p>

                          <p className="mt-1 truncate text-xs text-neutral-400">
                            /{post.slug || "untitled"}
                          </p>

                          {post.excerpt && (
                            <p className="mt-1 truncate text-xs text-neutral-500">
                              {post.excerpt}
                            </p>
                          )}
                        </div>
                      </td>

                      <td className="px-5 py-4">
                        <span
                          className={`inline-flex rounded px-2.5 py-1 text-xs font-medium capitalize ${
                            STATUS_STYLES[status] ||
                            "bg-neutral-100 text-neutral-700"
                          }`}
                        >
                          {status.replace("_", " ")}
                        </span>
                      </td>

                      <td className="px-5 py-4">
                        <span className="text-sm text-neutral-600">
                          {getCategoryName(post)}
                        </span>
                      </td>

                      <td className="px-5 py-4 text-sm text-neutral-600">
                        {getAuthorName(post)}
                      </td>

                      <td className="px-5 py-4 text-right text-sm tabular-nums text-neutral-500">
                        {getWordCount(post).toLocaleString()}
                      </td>

                      <td className="whitespace-nowrap px-5 py-4 text-sm text-neutral-500">
                        {formatDate(getPostTimestamp(post))}
                      </td>

                      <td className="px-5 py-4 text-right">
                        <div className="flex items-center justify-end gap-1">

                          {status === "published" && (
                            <a
                              href={`/blog/${publicationSlug}/${post.slug || "untitled"}`}
                              target="_blank"
                              rel="noopener noreferrer"
                              title="View Live"
                              aria-label={`View ${post.title || "Untitled"} live`}
                              className="rounded p-2 text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900"
                            >
                              <ArrowUpRight size={16} />
                            </a>
                          )}

                          {canEdit && (
                            <Link
                              to={`/dashboard/posts/${post.id}/edit`}
                              title="Edit"
                              aria-label={`Edit ${post.title || "Untitled"}`}
                              className="rounded p-2 text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900"
                            >
                              <Edit3 size={16} />
                            </Link>
                          )}

                          {status === "draft" && canPublish && (
                            <button
                              type="button"
                              title="Publish post"
                              aria-label={`Publish ${post.title || "Untitled"}`}
                              disabled={isMutating}
                              onClick={() => handlePublish(post)}
                              className="rounded p-2 text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900 disabled:opacity-40"
                            >
                              <Send size={16} />
                            </button>
                          )}

                          {status === "published" && canArchive && (
                            <button
                              type="button"
                              title="Archive"
                              aria-label={`Archive ${post.title || "Untitled"}`}
                              disabled={isMutating}
                              onClick={() => handleArchive(post)}
                              className="rounded p-2 text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900 disabled:opacity-40"
                            >
                              <Archive size={16} />
                            </button>
                          )}

                          {canDeletePost(post) && (
                            <button
                              type="button"
                              title="Delete"
                              aria-label={`Delete ${post.title || "Untitled"}`}
                              disabled={isMutating}
                              onClick={() => handleDelete(post)}
                              className="rounded p-2 text-neutral-500 transition hover:bg-neutral-100 hover:text-neutral-900 disabled:opacity-40"
                            >
                              <Trash2 size={16} />
                            </button>
                          )}

                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="flex flex-col gap-3 border-t border-neutral-200 px-5 py-4 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-neutral-500">
              Showing {posts.length} of {totalPosts} posts
            </p>

            <div className="flex items-center gap-2">
              <button
                type="button"
                disabled={page <= 1}
                onClick={() =>
                  setPage((previous) => previous - 1)
                }
                className="rounded border border-neutral-200 px-3 py-2 text-sm text-neutral-600 transition hover:bg-neutral-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Previous
              </button>

              <span className="px-2 text-sm text-neutral-500">
                Page {page} of {totalPages}
              </span>

              <button
                type="button"
                disabled={page >= totalPages}
                onClick={() =>
                  setPage((previous) => previous + 1)
                }
                className="rounded border border-neutral-200 px-3 py-2 text-sm text-neutral-600 transition hover:bg-neutral-50 disabled:cursor-not-allowed disabled:opacity-40"
              >
                Next
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
