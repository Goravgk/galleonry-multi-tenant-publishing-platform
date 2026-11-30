
import { Link } from "react-router";
import { useQueries, useQuery } from "@tanstack/react-query";
import {
  FileText,
  CalendarClock,
  ArrowRight,
  ArrowUpRight,
  Plus,
} from "lucide-react";

import { useActivePublication } from "../../context/ActivePublicationContextValue";
import { RoleGuard } from "../../components/RoleGuard";
import { listPosts } from "../../api/posts";
import { getPostStatus } from "../../utils/postStatus";

const formatScheduleDate = (date) => {
  const parsedDate = new Date(date);

  if (Number.isNaN(parsedDate.getTime())) {
    return "Date unavailable";
  }

  return parsedDate.toLocaleString("en-IN", {
    day: "numeric",
    month: "short",
    hour: "2-digit",
    minute: "2-digit",
  });
};

export function DashboardOverview() {
  const { activePublication } = useActivePublication();

  const publicationSlug = activePublication?.slug;

  const {
    data,
    isLoading: postsLoading,
    isError: postsError,
    refetch,
  } = useQuery({
    queryKey: ["posts", publicationSlug, "overview"],
    queryFn: () =>
      listPosts({
        ordering: "-updated_at",
        page_size: 5,
      }),
    enabled: Boolean(publicationSlug),
  });

  const countQueries = useQueries({
    queries: ["published", "draft", "scheduled"].map(
      (status) => ({
        queryKey: ["posts", publicationSlug, "overview-count", status],
        queryFn: () =>
          listPosts({
            status,
            page_size: status === "scheduled" ? 5 : 1,
          }),
        enabled: Boolean(publicationSlug),
      })
    ),
  });

  const posts = data === undefined
    ? []
    : Array.isArray(data)
      ? data
      : data.results;

  const totalCount =
    typeof data?.count === "number"
      ? data.count
      : posts.length;

  const countFor = (query) =>
    query?.data?.count ??
    (Array.isArray(query?.data)
      ? query.data.length
      : query?.data?.results?.length ?? 0);

  const publishedCount = countFor(countQueries[0]);
  const draftCount = countFor(countQueries[1]);
  const scheduledCount = countFor(countQueries[2]);
  const scheduledData = countQueries[2]?.data;
  const scheduledPosts = Array.isArray(scheduledData)
    ? scheduledData
    : scheduledData?.results ?? [];
  const visibleScheduledPosts = scheduledPosts.slice(0, 5);
  const recentPosts = posts.slice(0, 5);
  const overviewIsLoading =
    postsLoading || countQueries.some((query) => query.isLoading);
  const overviewIsError =
    postsError || countQueries.some((query) => query.isError);

  const metrics = [
    {
      label: "Total Posts",
      value: totalCount,
      color: "#52525B",
    },
    {
      label: "Published",
      value: publishedCount,
      color: "#047857",
    },
    {
      label: "Drafts",
      value: draftCount,
      color: "#B45309",
    },
    {
      label: "Scheduled",
      value: scheduledCount,
      color: "#1D4ED8",
    },
  ];

  return (
    <div className="mx-auto w-full max-w-6xl px-8">

      <section className="pb-7 pt-2">
        <div className="flex flex-wrap items-end justify-between gap-4">

          <div>
            <h1 className="font-display text-3xl font-normal tracking-tight text-[#141413] sm:text-4xl">
              Overview
            </h1>

            <p className="mt-2 text-sm text-[#6E6D68]">
              Your publication at a glance.
            </p>
          </div>

          <div className="flex items-center gap-5">

            {publicationSlug && (
              <a
                href={`/blog/${publicationSlug}`}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1 text-xs text-[#6E6D68] transition hover:text-[#B83A2D]"
              >
                View live publication
                <ArrowUpRight size={13} />
              </a>
            )}

            {posts.length > 0 && (
              <RoleGuard action="post:create">
                <Link
                  to="/dashboard/posts/new"
                  className="inline-flex items-center gap-2 rounded bg-[#141413] px-4 py-2.5 text-xs font-medium text-white transition hover:bg-[#B83A2D]"
                >
                  <Plus size={14} />
                  New Post
                </Link>
              </RoleGuard>
            )}

          </div>
        </div>
      </section>

      {overviewIsError && (
        <div
          role="alert"
          className="mb-5 flex items-center justify-between gap-4 border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          <span>Some dashboard information could not be loaded.</span>
          <button
            type="button"
            onClick={() =>
              Promise.all([
                refetch(),
                ...countQueries.map((query) => query.refetch()),
              ])
            }
            className="shrink-0 font-medium underline"
          >
            Try again
          </button>
        </div>
      )}

      <section
        aria-label="Publication statistics"
        className="grid grid-cols-1 divide-y divide-[#E5E5E3] border border-[#E5E5E3] bg-white sm:grid-cols-2 sm:divide-y-0 sm:divide-x lg:grid-cols-4"
      >

        {metrics.map((item) => (
          <div
            key={item.label}
            className="flex flex-col gap-3 px-5 py-5"
          >

            <div className="flex items-center justify-between">

              <span className="text-xs font-medium text-[#6E6D68]">
                {item.label}
              </span>

              <span
                className="h-2 w-2 rounded-full"
                style={{ backgroundColor: item.color }}
              />

            </div>

            {overviewIsLoading ? (
              <div className="h-8 w-12 animate-pulse rounded-sm bg-[#EAE8E3]" />
            ) : (
              <span className="font-mono text-[26px] leading-tight tabular-nums text-[#141413]">
                {item.value}
              </span>
            )}

          </div>
        ))}

      </section>

      <section className="mt-8 grid grid-cols-1 border border-[#E5E5E3] bg-white lg:grid-cols-12">

        <div className="flex flex-col lg:col-span-7 lg:border-r lg:border-[#E5E5E3]">

          <div className="flex items-center justify-between border-b border-[#E5E5E3] px-5 py-4">

            <h2 className="text-sm font-medium text-[#141413]">
              Recent Posts
            </h2>

            <Link
              to="/dashboard/posts"
              className="inline-flex items-center gap-1 text-xs text-[#6E6D68] transition hover:text-[#141413]"
            >
              View all posts
              <ArrowRight size={13} />
            </Link>

          </div>

          {overviewIsLoading ? (

            <div className="divide-y divide-[#E5E5E3]">
              {[1, 2, 3, 4].map((item) => (
                <div key={item} className="px-5 py-5">
                  <div className="h-4 w-2/3 animate-pulse rounded-sm bg-[#EAE8E3]" />
                  <div className="mt-3 h-3 w-1/3 animate-pulse rounded-sm bg-[#F0EFEA]" />
                </div>
              ))}
            </div>

          ) : recentPosts.length === 0 ? (

            <div className="flex flex-col items-center px-5 py-14 text-center">

              <FileText
                size={25}
                strokeWidth={1.3}
                className="mb-3 text-[#9E9C95]"
              />

              <p className="text-sm font-medium text-[#141413]">
                No posts yet
              </p>

              <p className="mt-1 text-xs text-[#6E6D68]">
                Start writing your first story.
              </p>

              <RoleGuard action="post:create">
                <Link
                  to="/dashboard/posts/new"
                  className="mt-4 inline-flex items-center gap-2 bg-[#141413] px-4 py-2 text-xs font-medium text-white transition hover:bg-[#B83A2D]"
                >
                  <Plus size={13} />
                  Create first post
                </Link>
              </RoleGuard>

            </div>

          ) : (

            <div className="divide-y divide-[#E5E5E3]">

              {recentPosts.map((post) => (
                <div
                  key={post.id}
                  className="flex items-center justify-between gap-4 px-5 py-4 transition hover:bg-[#F7F7F5]"
                >

                  <div className="min-w-0">

                    <Link
                      to={`/dashboard/posts/${post.id}/edit`}
                      className="block truncate text-sm font-medium text-[#141413] hover:underline"
                    >
                      {post.title || "Untitled post"}
                    </Link>

                    <div className="mt-1 flex items-center gap-2 text-[11px] text-[#6E6D68]">

                      <span className="capitalize">
                        {getPostStatus(post).replace("_", " ")}
                      </span>

                      {post.updated_at && (
                        <>
                          <span>·</span>

                          <span>
                            {new Date(
                              post.updated_at
                            ).toLocaleDateString("en-IN", {
                              day: "numeric",
                              month: "short",
                            })}
                          </span>
                        </>
                      )}

                    </div>
                  </div>

                  <RoleGuard action="post:edit" resource={post}>
                    <Link
                      to={`/dashboard/posts/${post.id}/edit`}
                      className="shrink-0 text-xs font-medium text-[#6E6D68] transition hover:text-[#B83A2D]"
                    >
                      Edit
                    </Link>
                  </RoleGuard>

                </div>
              ))}

            </div>

          )}

        </div>

        <div className="flex flex-col border-t border-[#E5E5E3] lg:col-span-5 lg:border-t-0">

          <div className="flex items-center justify-between border-b border-[#E5E5E3] px-5 py-4">

            <h2 className="text-sm font-medium text-[#141413]">
              Scheduled Posts
            </h2>

            <span className="text-[10px] uppercase tracking-wider text-[#9E9C95]">
              {scheduledCount} scheduled
            </span>

          </div>

          {overviewIsLoading ? (

            <div className="divide-y divide-[#E5E5E3]">
              {[1, 2, 3].map((item) => (
                <div key={item} className="px-5 py-5">
                  <div className="h-4 w-3/4 animate-pulse rounded-sm bg-[#EAE8E3]" />
                  <div className="mt-3 h-3 w-1/2 animate-pulse rounded-sm bg-[#F0EFEA]" />
                </div>
              ))}
            </div>

          ) : visibleScheduledPosts.length === 0 ? (

            <div className="flex flex-1 flex-col items-center justify-center px-5 py-12 text-center">

              <CalendarClock
                size={24}
                strokeWidth={1.3}
                className="mb-3 text-[#9E9C95]"
              />

              <p className="text-sm font-medium text-[#141413]">
                No upcoming posts
              </p>

              <p className="mt-1 text-xs text-[#6E6D68]">
                Schedule a post to plan its publication.
              </p>

            </div>

          ) : (

            <div className="divide-y divide-[#E5E5E3]">

              {visibleScheduledPosts.map((post) => (
                <div
                  key={post.id}
                  className="flex items-center justify-between gap-3 px-5 py-4 transition hover:bg-[#F7F7F5]"
                >

                  <div className="min-w-0">

                    <p className="truncate text-sm font-medium text-[#141413]">
                      {post.title || "Untitled post"}
                    </p>

                    <p className="mt-1 text-[11px] text-[#6E6D68]">
                      {post.published_at
                        ? formatScheduleDate(post.published_at)
                        : "Date unavailable"}
                    </p>

                  </div>

                  <Link
                    to={`/dashboard/posts/${post.id}/edit`}
                    className="shrink-0 text-xs font-medium text-[#141413] transition hover:text-[#B83A2D]"
                  >
                    Edit
                  </Link>

                </div>
              ))}

            </div>

          )}

          <div className="mt-auto border-t border-[#E5E5E3] px-5 py-4">

            <Link
              to="/dashboard/posts"
              className="inline-flex items-center gap-1 text-xs text-[#6E6D68] transition hover:text-[#141413]"
            >
              Manage editorial pipeline
              <ArrowUpRight size={13} />
            </Link>

          </div>

        </div>

      </section>

    </div>
  );
}

export default DashboardOverview;
