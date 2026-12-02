import { useEffect } from "react";
import {
  Link,
  useNavigate,
  useOutletContext,
  useParams,
  useSearchParams,
} from "react-router";
import {
  keepPreviousData,
  useQuery,
} from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Clock } from "lucide-react";

import { listPublicPosts } from "../../api/public";
import {
  formatPublishedDate,
  getAuthorDisplay,
  getCategoryName,
  getReadTime,
} from "../../utils/publicEditorial";

function ResultsSkeleton() {
  return (
    <div role="status" aria-label="Loading search results">
      {[0, 1, 2, 3].map((item) => (
        <div
          key={item}
          className="grid animate-pulse gap-3 border-t border-[#E5E2DC] py-6 sm:grid-cols-[140px_minmax(0,1fr)] sm:gap-5"
        >
          <div className="h-3 w-24 bg-[#E5E2DC]" />
          <div>
            <div className="h-6 w-4/5 bg-[#E5E2DC]" />
            <div className="mt-3 h-3 w-full bg-[#E5E2DC]" />
            <div className="mt-2 h-3 w-2/3 bg-[#E5E2DC]" />
          </div>
        </div>
      ))}
    </div>
  );
}

export default function Search() {
  const { slug } = useParams();
  const { publication } = useOutletContext();
  const navigate = useNavigate();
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
  const hasFilters = Boolean(query || category || tag);
  const publicationName = publication?.name || "Publication";

  useEffect(() => {
    document.title = query
      ? `Search “${query}” | ${publicationName}`
      : `Search | ${publicationName}`;

    return () => {
      document.title = publicationName;
    };
  }, [publicationName, query]);

  const {
    data,
    isLoading,
    isFetching,
    isError,
  } = useQuery({
    queryKey: [
      "public-post-search",
      slug,
      query,
      category,
      tag,
      page,
    ],
    queryFn: () =>
      listPublicPosts(slug, {
        search: query,
        category,
        tag,
        page,
        page_size: 20,
      }),
    enabled: Boolean(slug && hasFilters),
    placeholderData: keepPreviousData,
  });

  const posts = Array.isArray(data?.results)
    ? data.results
    : Array.isArray(data)
      ? data
      : [];

  const updatePage = (nextPage) => {
    const next = new URLSearchParams(searchParams);
    if (nextPage > 1) {
      next.set("page", String(nextPage));
    } else {
      next.delete("page");
    }
    setSearchParams(next);
    document
      .getElementById("public-reader")
      ?.scrollTo({ top: 0, behavior: "smooth" });
  };

  const clearFilters = () =>
    navigate(`/blog/${encodeURIComponent(slug)}`);

  return (
    <section className="mx-auto max-w-3xl px-5 py-8 sm:py-10">
      <Link
        to={`/blog/${encodeURIComponent(slug)}`}
        className="inline-flex items-center gap-2 text-xs text-[#6B6860] hover:text-[#1A1A1A]"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to dispatches
      </Link>

      <header className="mt-7 border-b border-[#E5E2DC] pb-5">
        <p className="text-[10px] font-semibold uppercase tracking-[0.14em] text-[#6B6860]">
          Search the archive
        </p>
        <h1
          className="mt-2 text-3xl font-medium tracking-tight sm:text-4xl"
          style={{ fontFamily: "var(--pub-font-heading)" }}
        >
          {query ? `Results for “${query}”` : "Filtered dispatches"}
        </h1>
        {(category || tag) && (
          <p className="mt-2 text-sm text-[#6B6860]">
            {category && <span>Section: {category}</span>}
            {category && tag && <span> · </span>}
            {tag && <span>Tag: {tag}</span>}
          </p>
        )}
      </header>

      {!hasFilters ? (
        <p className="py-12 text-sm text-[#6B6860]">
          Choose a section or open search to explore dispatches.
        </p>
      ) : isLoading ? (
        <ResultsSkeleton />
      ) : isError ? (
        <p role="alert" className="py-12 text-sm text-[#6B6860]">
          Search results could not be loaded. Please try again.
        </p>
      ) : posts.length === 0 ? (
        <div className="border-b border-[#E5E2DC] py-12">
          <h2
            className="text-2xl"
            style={{ fontFamily: "var(--pub-font-heading)" }}
          >
            No dispatches match these filters
          </h2>
          <p className="mt-2 text-sm text-[#6B6860]">
            Try another search or section.
          </p>
          <button
            type="button"
            onClick={clearFilters}
            className="mt-4 border-b border-[#1A1A1A] pb-1 text-sm font-medium text-[#1A1A1A]"
          >
            Clear filters
          </button>
        </div>
      ) : (
        <div
          className={`transition-opacity ${
            isFetching ? "opacity-70" : "opacity-100"
          }`}
          aria-busy={isFetching}
        >
          {posts.map((post) => {
            const date = formatPublishedDate(
              post.published_at || post.created_at
            );
            const author = getAuthorDisplay(post);
            const categoryName = getCategoryName(post);

            return (
              <article
                key={post.id || post.slug}
                className="grid gap-2 border-b border-[#E5E2DC] py-6 sm:grid-cols-[140px_minmax(0,1fr)] sm:gap-5"
              >
                <div className="flex flex-wrap items-baseline gap-x-2 text-[10px] font-medium uppercase tracking-[0.08em] text-[#6B6860] sm:flex-col sm:items-start sm:gap-1">
                  {date && (
                    <time dateTime={post.published_at}>
                      {date}
                    </time>
                  )}
                  <span className="normal-case tracking-normal">
                    <Clock className="mr-1 inline h-3 w-3" />
                    {getReadTime(post)}
                  </span>
                </div>
                <div>
                  {categoryName && (
                    <p className="mb-1 text-[10px] font-semibold uppercase tracking-wider text-[#B91C1C]">
                      {categoryName}
                    </p>
                  )}
                  <Link
                    to={`/blog/${encodeURIComponent(slug)}/${encodeURIComponent(post.slug)}`}
                    className="group"
                  >
                    <h2
                      className="text-2xl font-medium leading-tight tracking-tight group-hover:underline decoration-1 underline-offset-2"
                      style={{
                        fontFamily: "var(--pub-font-heading)",
                      }}
                    >
                      {post.title}
                    </h2>
                    {post.excerpt && (
                      <p className="mt-2 line-clamp-2 text-sm leading-6 text-[#6B6860]">
                        {post.excerpt}
                      </p>
                    )}
                  </Link>
                  {author && (
                    <p className="mt-2 text-xs text-[#6B6860]">
                      By {author}
                    </p>
                  )}
                </div>
              </article>
            );
          })}

          {(data?.previous || data?.next) && (
            <nav
              aria-label="Search result pages"
              className="flex items-center justify-between border-t border-[#E5E2DC] py-5"
            >
              <button
                type="button"
                disabled={!data?.previous || page <= 1}
                onClick={() => updatePage(page - 1)}
                className="inline-flex items-center gap-2 text-sm font-medium disabled:opacity-40"
              >
                <ArrowLeft className="h-4 w-4" />
                Previous
              </button>
              <span className="text-xs text-[#6B6860]">
                Page {page}
              </span>
              <button
                type="button"
                disabled={!data?.next}
                onClick={() => updatePage(page + 1)}
                className="inline-flex items-center gap-2 text-sm font-medium disabled:opacity-40"
              >
                Next
                <ArrowRight className="h-4 w-4" />
              </button>
            </nav>
          )}
        </div>
      )}
    </section>
  );
}
