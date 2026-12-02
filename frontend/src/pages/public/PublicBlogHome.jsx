import {
  Link,
  useOutletContext,
  useParams,
  useSearchParams,
} from "react-router";
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight } from "lucide-react";

import { listPublicPosts } from "../../api/public";
import {
  formatPublishedDate,
  getAuthorDisplay,
  getCategoryName,
  getReadTime,
} from "../../utils/publicEditorial";

function PostMetadata({ post }) {
  const date = formatPublishedDate(
    post.published_at || post.created_at,
    { month: "long" }
  );
  const author = getAuthorDisplay(post);
  const metadata = [
    author && `BY ${author}`,
    date,
    getReadTime(post),
  ]
    .filter(Boolean)
    .join(" · ");

  return (
    <p className="text-xs uppercase tracking-wider text-[#6B6860]">
      {metadata}
    </p>
  );
}

function ArticleLink({ slug, post, children, className = "" }) {
  return (
    <Link
      to={`/blog/${encodeURIComponent(slug)}/${encodeURIComponent(post.slug)}`}
      className={className}
    >
      {children}
    </Link>
  );
}

function EditorialSkeleton() {
  return (
    <div
      className="mx-auto max-w-6xl px-5 py-8 sm:py-10"
      aria-label="Loading dispatches"
      role="status"
    >
      <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_15rem] lg:gap-12">
        <div className="min-w-0">
          <div className="animate-pulse border-b border-[#E5E2DC] pb-8">
            <div className="h-3 w-24 bg-[#E5E2DC]" />
            <div className="mt-5 h-9 w-11/12 bg-[#E5E2DC]" />
            <div className="mt-2 h-9 w-3/4 bg-[#E5E2DC]" />
            <div className="mt-5 h-4 w-full bg-[#E5E2DC]" />
            <div className="mt-2 h-4 w-4/5 bg-[#E5E2DC]" />
            <div className="mt-6 h-3 w-48 bg-[#E5E2DC]" />
            <div className="mt-7 aspect-[16/9] w-full bg-[#E5E2DC]" />
          </div>
          <div className="mt-8 animate-pulse">
            {[0, 1, 2].map((item) => (
              <div
                key={item}
                className="border-b border-[#E5E2DC] py-6"
              >
                <div className="h-4 w-20 rounded-full bg-[#E5E2DC]" />
                <div className="mt-3 h-6 w-4/5 bg-[#E5E2DC]" />
                <div className="mt-3 h-3 w-full bg-[#E5E2DC]" />
                <div className="mt-2 h-3 w-2/3 bg-[#E5E2DC]" />
              </div>
            ))}
          </div>
        </div>
        <aside className="hidden animate-pulse space-y-8 lg:block lg:border-l lg:border-[#E5E2DC] lg:pl-7">
          {[0, 1].map((item) => (
            <div
              key={item}
              className="space-y-3"
            >
              <div className="h-3 w-28 bg-[#E5E2DC]" />
              <div className="h-3 w-full bg-[#E5E2DC]" />
              <div className="h-3 w-4/5 bg-[#E5E2DC]" />
            </div>
          ))}
        </aside>
      </div>
    </div>
  );
}

export default function PublicBlogHome() {
  const { slug } = useParams();
  const { publication, categories = [] } = useOutletContext();
  const [searchParams, setSearchParams] = useSearchParams();

  const query = (
    searchParams.get("q") ||
    searchParams.get("search") ||
    ""
  ).trim();
  const category = searchParams.get("category") || "";
  const tag = searchParams.get("tag") || "";
  const page = Math.max(
    1,
    Number(searchParams.get("page") || "1") || 1
  );

  const {
    data: postsData,
    isLoading,
    isFetching,
    isError,
  } = useQuery({
    queryKey: [
      "public-posts",
      slug,
      { q: query, category, tag, page, pageSize: 12 },
    ],
    queryFn: () =>
      listPublicPosts(slug, {
        q: query,
        category,
        tag,
        page,
        page_size: 12,
      }),
    enabled: Boolean(slug),
    placeholderData: (previous) => previous,
  });

  const posts = postsData?.results || [];
  const lead = posts[0];
  const followingPosts = posts.slice(1);
  const publicCategories = Array.isArray(categories)
    ? categories
    : [];
  const hasSidebar =
    posts.length >= 3 &&
    Boolean(publication?.description || publicCategories.length);
  const hasFilters = Boolean(query || category || tag);

  const changePage = (nextPage) => {
    const next = new URLSearchParams(searchParams);

    if (nextPage > 1) {
      next.set("page", String(nextPage));
    } else {
      next.delete("page");
    }

    setSearchParams(next);
  };

  const clearFilters = () => setSearchParams({});
  const updateCategory = (categorySlug) => {
    const next = new URLSearchParams(searchParams);

    if (categorySlug) {
      next.set("category", categorySlug);
    } else {
      next.delete("category");
    }

    next.delete("page");
    setSearchParams(next);
  };

  if (isLoading) {
    return <EditorialSkeleton />;
  }

  if (isError) {
    return (
      <div className="mx-auto max-w-3xl px-5 py-16 text-sm text-[#6B6860]">
        Dispatches could not be loaded. Please try again.
      </div>
    );
  }

  if (!lead) {
    return (
      <div className="mx-auto max-w-3xl px-5 py-20 text-center">
        <h2
          className="text-2xl"
          style={{ fontFamily: "var(--pub-font-heading)" }}
        >
          {hasFilters
            ? "No dispatches match these filters"
            : "No dispatches published yet"}
        </h2>
        <p className="mt-2 text-sm text-[#6B6860]">
          {hasFilters
            ? "Try another section or clear your filters."
            : "New stories will appear here when they are published."}
        </p>
        {hasFilters && (
          <button
            type="button"
            onClick={clearFilters}
            className="mt-5 border-b border-[#1A1A1A] pb-1 text-sm font-medium text-[#1A1A1A]"
          >
            Clear filters
          </button>
        )}
      </div>
    );
  }

  const leadCategory = getCategoryName(lead);

  return (
    <div
      className={`px-5 py-8 transition-opacity sm:py-10 ${
        isFetching ? "opacity-70" : "opacity-100"
      }`}
      aria-busy={isFetching}
    >
      <div
        className={`grid gap-10 lg:gap-12 ${
          hasSidebar
            ? "lg:grid-cols-[minmax(0,1fr)_15rem]"
            : "mx-auto max-w-4xl"
        }`}
      >
        <div className="min-w-0">
          <article className="min-w-0 border-b border-[#E5E2DC] pb-8">
            {leadCategory && (
              <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-[#B91C1C]">
                {leadCategory}
              </p>
            )}
            <ArticleLink slug={slug} post={lead} className="group">
              <h1
                className="break-words [overflow-wrap:anywhere] font-serif text-3xl font-bold leading-tight tracking-tight sm:text-4xl"
                style={{ fontFamily: "var(--pub-font-heading)" }}
              >
                <span className="group-hover:underline decoration-1 underline-offset-4">
                  {lead.title}
                </span>
              </h1>
              {lead.excerpt && (
                <p className="mt-4 max-w-3xl text-base leading-7 text-[#6B6860] sm:text-lg">
                  {lead.excerpt}
                </p>
              )}
            </ArticleLink>
            <div className="mt-4">
              <PostMetadata post={lead} />
            </div>
            {lead.cover_image_url && (
              <ArticleLink
                slug={slug}
                post={lead}
                className="group mt-6 block w-full"
              >
                <div className="aspect-[16/9] w-full overflow-hidden border border-[#E5E2DC]">
                  <img
                    src={lead.cover_image_url}
                    alt={lead.title || ""}
                    className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-[1.02]"
                    loading="lazy"
                  />
                </div>
              </ArticleLink>
            )}
          </article>

          {followingPosts.length > 0 && (
            <section aria-label="More published dispatches">
              {hasFilters && (
                <div className="flex items-center justify-between gap-4 border-b border-[#E5E2DC] py-3">
                  <p className="text-xs text-[#6B6860]">
                    More matching dispatches
                  </p>
                  <button
                    type="button"
                    onClick={clearFilters}
                    className="shrink-0 text-xs text-[#6B6860] underline underline-offset-2 hover:text-[#1A1A1A]"
                  >
                    Clear filters
                  </button>
                </div>
              )}
              {followingPosts.map((post) => {
                const postCategory = getCategoryName(post);

                return (
                  <article
                    key={post.id || post.slug}
                    className="border-b border-[#E5E2DC] py-6 last:border-b-0 sm:py-7"
                  >
                    {postCategory && (
                      <span className="inline-flex rounded-full border border-[#E5E2DC] px-2.5 py-1 text-[10px] font-semibold uppercase tracking-wider text-[#B91C1C]">
                        {postCategory}
                      </span>
                    )}
                    <ArticleLink
                      slug={slug}
                      post={post}
                      className="group block"
                    >
                      <h2
                        className="mt-2 break-words [overflow-wrap:anywhere] font-serif text-2xl font-semibold leading-tight tracking-tight group-hover:underline decoration-1 underline-offset-2"
                        style={{
                          fontFamily: "var(--pub-font-heading)",
                        }}
                      >
                        {post.title}
                      </h2>
                      {post.excerpt && (
                        <p className="mt-2 max-w-3xl text-sm leading-6 text-[#6B6860] sm:text-base">
                          {post.excerpt}
                        </p>
                      )}
                    </ArticleLink>
                    <div className="mt-3">
                      <PostMetadata post={post} />
                    </div>
                  </article>
                );
              })}
            </section>
          )}

          {(postsData?.previous || postsData?.next) && (
            <nav
              aria-label="Dispatch pages"
              className="flex items-center justify-between border-t border-[#E5E2DC] py-5"
            >
              <button
                type="button"
                disabled={!postsData.previous || page <= 1}
                onClick={() => changePage(page - 1)}
                className="inline-flex items-center gap-2 text-sm font-medium text-[#1A1A1A] disabled:opacity-40"
              >
                <ArrowLeft className="h-4 w-4" />
                Previous
              </button>
              <span className="text-xs text-[#6B6860]">
                Page {page}
              </span>
              <button
                type="button"
                disabled={!postsData.next}
                onClick={() => changePage(page + 1)}
                className="inline-flex items-center gap-2 text-sm font-medium text-[#1A1A1A] disabled:opacity-40"
              >
                Next
                <ArrowRight className="h-4 w-4" />
              </button>
            </nav>
          )}
        </div>

        {hasSidebar && (
          <aside className="hidden min-w-0 space-y-8 lg:block lg:border-l lg:border-[#E5E2DC] lg:pl-7">
            {publication?.description && (
              <section>
                <h2 className="text-xs font-semibold uppercase tracking-[0.12em]">
                  About this publication
                </h2>
                <p className="mt-3 text-sm leading-6 text-[#6B6860]">
                  {publication.description}
                </p>
              </section>
            )}

            {publicCategories.length > 0 && (
              <section>
                <h2 className="text-xs font-semibold uppercase tracking-[0.12em]">
                  Sections
                </h2>
                <div className="mt-3 flex flex-col items-start gap-2">
                  <button
                    type="button"
                    aria-current={!category ? "page" : undefined}
                    onClick={() => updateCategory("")}
                    className={`text-left text-sm ${
                      !category
                        ? "font-semibold text-[#1A1A1A]"
                        : "text-[#6B6860] hover:text-[#1A1A1A]"
                    }`}
                  >
                    All dispatches
                  </button>
                  {publicCategories.map((item) => {
                    const categorySlug = item.slug || item.name;
                    const isSelected = category === categorySlug;

                    return (
                      <button
                        key={item.id || categorySlug}
                        type="button"
                        aria-current={isSelected ? "page" : undefined}
                        onClick={() =>
                          updateCategory(
                            isSelected ? "" : categorySlug
                          )
                        }
                        className={`text-left text-sm ${
                          isSelected
                            ? "font-semibold text-[#1A1A1A]"
                            : "text-[#6B6860] hover:text-[#1A1A1A]"
                        }`}
                      >
                        {item.name}
                      </button>
                    );
                  })}
                </div>
              </section>
            )}
          </aside>
        )}
      </div>
    </div>
  );
}
