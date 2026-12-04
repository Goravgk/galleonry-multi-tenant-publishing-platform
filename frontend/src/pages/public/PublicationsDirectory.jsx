import { useEffect, useRef, useState } from "react";
import { Link, useSearchParams } from "react-router";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  Search,
  X,
} from "lucide-react";

import { getFeaturedPublications } from "../../api/public";
import { useAuth } from "../../context/AuthContextValue";

const PAGE_SIZE = 9;

const MARK_ACCENTS = [
  "bg-[#A64B3E] text-[#FAF9F7]",
  "bg-[#292820] text-[#FAF9F7]",
  "bg-[#8C5828] text-[#FAF9F7]",
  "bg-[#3B5249] text-[#FAF9F7]",
  "bg-[#5C4B51] text-[#FAF9F7]",
  "bg-[#4A5568] text-[#FAF9F7]",
];


function getArticleCount(publication = {}) {
  const value =
    publication.articleCount ??
    publication.articles_count ??
    publication.published_posts_count ??
    publication.published_articles_count ??
    publication.posts_count ??
    0;

  const count = Number(value);

  return Number.isFinite(count) && count >= 0 ? count : 0;
}

function getPublicationSlug(publication = {}) {
  return String(
    publication.slug || publication.subdomain || ""
  ).trim();
}

function getPublicationAuthor(publication = {}) {
  return (
    publication.owner_name ||
    publication.author_name ||
    publication.owner?.name ||
    publication.author?.name ||
    ""
  );
}

function getPublicationDescription(publication = {}) {
  return (
    publication.description ||
    publication.tagline ||
    publication.subtitle ||
    ""
  );
}

function getPublicationInitial(publication = {}) {
  return (publication.name || "P")
    .trim()
    .charAt(0)
    .toUpperCase();
}

function getPublicationHref(publication = {}) {
  const slug = getPublicationSlug(publication);

  return slug
    ? `/blog/${encodeURIComponent(slug)}`
    : null;
}

function getSearchableArticleText(publication = {}) {
  const articles =
    publication.latest_articles ||
    publication.latest_posts ||
    publication.articles ||
    [];

  if (!Array.isArray(articles)) return "";

  return articles
    .map((article) =>
      [article?.title, article?.name, article?.excerpt]
        .filter(Boolean)
        .join(" ")
    )
    .join(" ");
}


function PublicationCard({ publication, index = 0 }) {
  const href = getPublicationHref(publication);
  const name = publication.name || "Untitled publication";
  const description = getPublicationDescription(publication);
  const author = getPublicationAuthor(publication);
  const articleCount = getArticleCount(publication);
  const accentClass = MARK_ACCENTS[index % MARK_ACCENTS.length];

  return (
    <article className="group flex flex-col justify-between border border-[#DCDAD3] bg-white p-5 shadow-[0_1px_2px_rgba(41,40,32,0.03)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#292820]/40 hover:shadow-[0_6px_18px_-10px_rgba(41,40,32,0.12)]">
      <div>
        <div className="flex items-center justify-between gap-3">
          <div
            aria-hidden="true"
            className={`flex h-9 w-9 shrink-0 items-center justify-center font-serif text-sm font-medium ${accentClass}`}
          >
            {getPublicationInitial(publication)}
          </div>

          <span className="whitespace-nowrap border border-[#E5E3DC] bg-[#FAF9F7] px-2.5 py-1 font-mono text-[10px] tracking-[0.08em] text-[#77746D]">
            {articleCount} {articleCount === 1 ? "ARTICLE" : "ARTICLES"}
          </span>
        </div>

        <h2 className="mt-4 font-serif text-xl leading-snug tracking-tight text-[#292820]">
          {href ? (
            <Link
              to={href}
              className="transition-colors group-hover:text-[#A64B3E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
            >
              {name}
            </Link>
          ) : (
            name
          )}
        </h2>

        {description ? (
          <p className="mt-2 line-clamp-2 text-[13px] leading-5 text-[#5E5B53]">
            {description}
          </p>
        ) : (
          <p className="mt-2 text-[12.5px] italic text-[#89867E]">
            Independent dispatches and essays.
          </p>
        )}
      </div>

      <div className="mt-5 flex items-center justify-between gap-3 border-t border-[#EAE8E1] pt-3">
        {author ? (
          <span className="truncate text-[11.5px] text-[#77746D]">
            By{" "}
            <span className="font-medium text-[#49473F]">
              {author}
            </span>
          </span>
        ) : (
          <span />
        )}

        {href && (
          <Link
            to={href}
            className="group/link inline-flex shrink-0 items-center gap-1.5 text-[13px] font-medium text-[#292820] transition-colors hover:text-[#A64B3E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#A64B3E]"
          >
            Read publication
            <ArrowUpRight
              size={15}
              className="transition-transform duration-200 group-hover/link:translate-x-0.5 group-hover/link:-translate-y-0.5"
              aria-hidden="true"
            />
          </Link>
        )}
      </div>
    </article>
  );
}

export function PublicationsDirectory() {
  const { user, isAuthenticated } = useAuth();
  const isLoggedIn = Boolean(user || isAuthenticated);

  const [navVisible, setNavVisible] = useState(true);
  const lastScrollY = useRef(0);

  useEffect(() => {
    const handleScroll = () => {
      const currentScrollY = window.scrollY;

      if (currentScrollY < 20) {
        setNavVisible(true);
      } else if (currentScrollY > lastScrollY.current && currentScrollY > 80) {
        setNavVisible(false);
      } else if (currentScrollY < lastScrollY.current) {
        setNavVisible(true);
      }

      lastScrollY.current = currentScrollY;
    };

    window.addEventListener("scroll", handleScroll, { passive: true });
    return () => window.removeEventListener("scroll", handleScroll);
  }, []);

  const [searchParams, setSearchParams] = useSearchParams();
  const queryParam = searchParams.get("q") || "";
  const pageParam = Math.max(1, Number(searchParams.get("page")) || 1);

  const [searchInput, setSearchInput] = useState(queryParam);

  useEffect(() => {
    setSearchInput(queryParam);
  }, [queryParam]);

  useEffect(() => {
    const trimmed = searchInput.trim();
    if (trimmed === queryParam) return;

    const timer = setTimeout(() => {
      const next = new URLSearchParams(searchParams);
      if (trimmed) {
        next.set("q", trimmed);
      } else {
        next.delete("q");
      }
      next.delete("page");
      setSearchParams(next, { replace: true });
    }, 300);

    return () => clearTimeout(timer);
  }, [searchInput, queryParam, searchParams, setSearchParams]);

  const { data, isLoading, isError, isFetching } = useQuery({
    queryKey: ["public", "featured-publications"],
    queryFn: getFeaturedPublications,
    staleTime: 60 * 1000,
    gcTime: 5 * 60 * 1000,
    retry: 1,
    refetchOnWindowFocus: false,
  });

  const rawList = Array.isArray(data?.results)
    ? data.results
    : Array.isArray(data?.data?.results)
      ? data.data.results
      : Array.isArray(data?.data)
        ? data.data
        : Array.isArray(data)
          ? data
          : [];

  const filteredList = queryParam
    ? rawList.filter((pub) => {
        const needle = queryParam.toLowerCase();
        return (
          (pub.name || "").toLowerCase().includes(needle) ||
          getPublicationDescription(pub).toLowerCase().includes(needle) ||
          getPublicationAuthor(pub).toLowerCase().includes(needle) ||
          getSearchableArticleText(pub).toLowerCase().includes(needle)
        );
      })
    : rawList;

  const totalCount = filteredList.length;
  const totalPages = Math.max(1, Math.ceil(totalCount / PAGE_SIZE));
  const currentPage = Math.min(pageParam, totalPages);

  const publications = filteredList.slice(
    (currentPage - 1) * PAGE_SIZE,
    currentPage * PAGE_SIZE
  );

  const hasPrev = currentPage > 1;
  const hasNext = currentPage < totalPages;

  function goToPage(nextPage) {
    const next = new URLSearchParams(searchParams);
    if (nextPage <= 1) {
      next.delete("page");
    } else {
      next.set("page", String(nextPage));
    }
    setSearchParams(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  function clearSearch() {
    setSearchInput("");
    const next = new URLSearchParams(searchParams);
    next.delete("q");
    next.delete("page");
    setSearchParams(next);
  }
  return (
    <div className="min-h-screen overflow-x-clip bg-[#FAF9F7] text-[#292820] antialiased">
      <header
        className={`sticky top-0 z-40 h-16 border-b border-[#E5E5E3] bg-[#FAF9F7]/95 backdrop-blur-sm transition-transform duration-300 ${
          navVisible ? "translate-y-0" : "-translate-y-full"
        }`}
      >
        <div className="mx-auto flex h-full max-w-6xl items-center justify-between gap-4 px-5 sm:px-8">
          <Link
            to="/"
            aria-label="Galleonry home"
            className="shrink-0 font-serif text-2xl tracking-tight text-[#292820] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4"
          >
            Galleonry
          </Link>

          <nav
            aria-label="Main navigation"
            className="flex items-center gap-4 text-[12px] sm:gap-7 sm:text-[13px]"
          >
            <Link
              to="/publications"
              className="font-medium text-[#292820] transition-colors"
            >
              Publications
            </Link>

            {isLoggedIn ? (
              <Link
                to="/dashboard"
                className="inline-flex items-center whitespace-nowrap bg-[#292820] px-3 py-2.5 text-white transition-colors hover:bg-[#A64B3E] sm:px-4"
              >
                <span>Open Studio</span>
                <ArrowRight
                  className="ml-2"
                  size={14}
                  aria-hidden="true"
                />
              </Link>
            ) : (
              <>
                <Link
                  to="/login"
                  className="whitespace-nowrap text-[#77746D] transition-colors hover:text-[#292820]"
                >
                  Sign in
                </Link>

                <Link
                  to="/register"
                  className="whitespace-nowrap bg-[#292820] px-3 py-2.5 text-white transition-colors hover:bg-[#A64B3E] sm:px-4"
                >
                  Start a Publication
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-5 py-10 sm:px-8 sm:py-12">
        <div className="border-b border-[#DCDAD3] pb-6">
          <div className="flex flex-col justify-between gap-6 md:flex-row md:items-end">
            <div>
              <p className="font-mono text-[10px] uppercase tracking-[0.14em] text-[#89867E]">
                Directory
              </p>

              <h1 className="mt-2 font-serif text-3xl tracking-tight text-[#292820] sm:text-5xl">
                All Publications
              </h1>

              <p className="mt-3 text-sm text-[#77746D]">
                Explore independent newsrooms, essays, and dispatches.
              </p>
            </div>

            <div className="w-full md:w-80">
              <label htmlFor="pub-search" className="sr-only">
                Search publications
              </label>
              <div className="relative flex items-center border border-[#DCDAD3] bg-white focus-within:border-[#292820]">
                <Search
                  size={15}
                  className="ml-3.5 shrink-0 text-[#89867E]"
                  aria-hidden="true"
                />
                <input
                  id="pub-search"
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Search by title or topic…"
                  className="w-full bg-transparent px-3 py-2.5 text-[13px] text-[#292820] placeholder-[#9B978E] focus:outline-none"
                />
                {searchInput && (
                  <button
                    type="button"
                    onClick={clearSearch}
                    aria-label="Clear search"
                    className="mr-2.5 p-1 text-[#89867E] hover:text-[#292820]"
                  >
                    <X size={14} />
                  </button>
                )}
              </div>
            </div>
          </div>

          {!isLoading && !isError && (
            <div className="mt-6 flex items-center justify-between font-mono text-[11px] text-[#77746D]">
              <span>
                {totalCount} {totalCount === 1 ? "PUBLICATION" : "PUBLICATIONS"}
                {queryParam ? ` MATCHING "${queryParam.toUpperCase()}"` : ""}
              </span>
              {isFetching && <span>UPDATING…</span>}
            </div>
          )}
        </div>

        <div className="pt-8">
          {isLoading ? (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {Array.from({ length: 6 }).map((_, idx) => (
                <div
                  key={idx}
                  className="space-y-3 border border-[#DCDAD3] bg-white p-5"
                >
                  <div className="h-9 w-9 animate-pulse bg-[#EAE8E1]" />
                  <div className="h-5 w-2/3 animate-pulse bg-[#EAE8E1]" />
                  <div className="h-3.5 w-full animate-pulse bg-[#EAE8E1]" />
                  <div className="h-3.5 w-4/5 animate-pulse bg-[#EAE8E1]" />
                </div>
              ))}
            </div>
          ) : isError ? (
            <div className="py-16 text-center">
              <p className="text-sm text-[#77746D]">
                Could not load publications. Please try again later.
              </p>
            </div>
          ) : publications.length === 0 ? (
            <div className="border border-[#DCDAD3] bg-white px-6 py-16 text-center">
              <h2 className="font-serif text-2xl text-[#292820]">
                No publications found
              </h2>
              <p className="mt-2 text-sm text-[#77746D]">
                {queryParam
                  ? `No publications matched "${queryParam}".`
                  : "No public publications have been created yet."}
              </p>
              {queryParam && (
                <button
                  type="button"
                  onClick={clearSearch}
                  className="mt-5 border border-[#292820] px-4 py-2 text-xs text-[#292820] transition-colors hover:bg-[#292820] hover:text-white"
                >
                  Clear search
                </button>
              )}
            </div>
          ) : (
            <>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {publications.map((publication, idx) => (
                  <PublicationCard
                    key={publication.id || getPublicationSlug(publication) || idx}
                    publication={publication}
                    index={(currentPage - 1) * PAGE_SIZE + idx}
                  />
                ))}
              </div>

              {totalPages > 1 && (
                <nav
                  aria-label="Pagination"
                  className="mt-10 flex items-center justify-between border-t border-[#DCDAD3] pt-6"
                >
                  <button
                    type="button"
                    disabled={!hasPrev}
                    onClick={() => goToPage(currentPage - 1)}
                    className="inline-flex items-center gap-2 border border-[#DCDAD3] bg-white px-4 py-2 text-[12px] text-[#292820] transition-colors hover:border-[#292820] disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    <ArrowLeft size={14} />
                    Previous
                  </button>

                  <span className="font-mono text-[11px] text-[#77746D]">
                    PAGE {currentPage} OF {totalPages}
                  </span>

                  <button
                    type="button"
                    disabled={!hasNext}
                    onClick={() => goToPage(currentPage + 1)}
                    className="inline-flex items-center gap-2 border border-[#DCDAD3] bg-white px-4 py-2 text-[12px] text-[#292820] transition-colors hover:border-[#292820] disabled:cursor-not-allowed disabled:opacity-40"
                  >
                    Next
                    <ArrowRight size={14} />
                  </button>
                </nav>
              )}
            </>
          )}
        </div>
      </main>

      <footer className="border-t border-[#E5E5E3] bg-[#FAF9F7]">
        <div className="mx-auto max-w-6xl px-5 py-5 sm:px-8">
          <p className="text-[11px] text-[#89867E]">
            © {new Date().getFullYear()} Galleonry. All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}

export default PublicationsDirectory;
