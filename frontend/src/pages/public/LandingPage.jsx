import { useEffect, useRef, useState } from "react";
import { Link } from "react-router";
import { useQuery } from "@tanstack/react-query";
import {
  ArrowRight,
  ArrowUpRight,
  BookOpen,
  RefreshCw,
} from "lucide-react";

import { getFeaturedPublications } from "../../api/public";
import { useAuth } from "../../context/AuthContextValue";


const QUERY_KEY = ["public", "featured-publications"];

const PLACEHOLDER_PUBLICATIONS = [];

const MARK_ACCENTS = [
  "bg-[#A64B3E] text-[#FAF9F7]",
  "bg-[#292820] text-[#FAF9F7]",
  "bg-[#8C5828] text-[#FAF9F7]",
  "bg-[#3B5249] text-[#FAF9F7]",
  "bg-[#5C4B51] text-[#FAF9F7]",
  "bg-[#4A5568] text-[#FAF9F7]",
];


function getArticleCount(publication = {}) {
  const rawValue =
    publication.articleCount ??
    publication.articles_count ??
    publication.article_count ??
    publication.postCount ??
    publication.posts_count ??
    publication.post_count ??
    publication.published_posts_count ??
    publication.published_articles_count ??
    publication.total_posts ??
    publication.total_articles ??
    publication._count?.posts ??
    publication._count?.articles ??
    publication.stats?.posts ??
    publication.stats?.articles ??
    (Array.isArray(publication.latest_articles)
      ? publication.latest_articles.length
      : null) ??
    (Array.isArray(publication.latest_posts)
      ? publication.latest_posts.length
      : null) ??
    (Array.isArray(publication.articles)
      ? publication.articles.length
      : null) ??
    (Array.isArray(publication.posts)
      ? publication.posts.length
      : 0);

  const count = Number(rawValue);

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


function normalizePublications(data) {
  if (Array.isArray(data?.results)) {
    return data.results;
  }

  if (Array.isArray(data?.data?.results)) {
    return data.data.results;
  }

  if (Array.isArray(data?.data)) {
    return data.data;
  }

  if (Array.isArray(data)) {
    return data;
  }

  return [];
}

function filterPublications(publications) {
  return publications.filter((publication) => {
    const name = (publication.name || "")
      .trim()
      .toLowerCase();

    if (PLACEHOLDER_PUBLICATIONS.includes(name)) {
      return false;
    }

    return true;
  });
}

function PublicationMark({ publication, index = 0 }) {
  const accentClass = MARK_ACCENTS[index % MARK_ACCENTS.length];

  return (
    <div
      aria-hidden="true"
      className={`flex h-9 w-9 shrink-0 items-center justify-center font-serif text-sm font-medium ${accentClass}`}
    >
      {getPublicationInitial(publication)}
    </div>
  );
}


function ArticleCount({ count }) {
  return (
    <span className="whitespace-nowrap border border-[#E5E3DC] bg-[#FAF9F7] px-2.5 py-1 font-mono text-[10px] tracking-[0.08em] text-[#77746D]">
      {count} {count === 1 ? "ARTICLE" : "ARTICLES"}
    </span>
  );
}


function PublicationLink({
  publication,
  children = "Read publication",
}) {
  const href = getPublicationHref(publication);

  if (!href) return null;

  return (
    <Link
      to={href}
      className="group/link inline-flex items-center gap-1.5 text-[13px] font-medium text-[#292820] transition-colors hover:text-[#A64B3E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#A64B3E]"
    >
      {children}

      <ArrowUpRight
        size={15}
        className="transition-transform duration-200 group-hover/link:translate-x-0.5 group-hover/link:-translate-y-0.5"
        aria-hidden="true"
      />
    </Link>
  );
}


function PublicationSkeleton() {
  return (
    <div
      role="status"
      aria-label="Loading publications"
      className="grid gap-4 md:grid-cols-2 lg:grid-cols-3"
    >
      {[1, 2, 3, 4, 5, 6].map((item) => (
        <div
          key={item}
          className="space-y-3 border border-[#DCDAD3] bg-white p-5"
        >
          <div className="h-8 w-8 animate-pulse bg-[#EAE8E1]" />
          <div className="h-5 w-2/3 animate-pulse bg-[#EAE8E1]" />
          <div className="h-3.5 w-full animate-pulse bg-[#EAE8E1]" />
          <div className="h-3.5 w-4/5 animate-pulse bg-[#EAE8E1]" />
        </div>
      ))}

      <span className="sr-only">
        Loading featured publications...
      </span>
    </div>
  );
}

function PublicationError({
  onRetry,
  isRetrying,
}) {
  return (
    <div
      role="alert"
      className="flex flex-col items-start gap-4 py-12"
    >
      <p className="font-serif text-2xl text-[#292820]">
        The publications could not be loaded.
      </p>

      <p className="max-w-lg text-sm leading-6 text-[#77746D]">
        Something went wrong while connecting to the
        newsroom. Please try again.
      </p>

      <button
        type="button"
        onClick={onRetry}
        disabled={isRetrying}
        className="inline-flex items-center gap-2 bg-[#292820] px-4 py-3 text-[13px] font-medium text-white transition-colors hover:bg-[#A64B3E] disabled:cursor-not-allowed disabled:opacity-60 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#A64B3E]"
      >
        <RefreshCw
          size={14}
          className={isRetrying ? "animate-spin" : ""}
          aria-hidden="true"
        />

        {isRetrying ? "Retrying..." : "Try again"}
      </button>
    </div>
  );
}


function PublicationEmptyState() {
  return (
    <div className="py-12">
      <BookOpen
        size={27}
        strokeWidth={1.4}
        className="mb-5 text-[#89867E]"
        aria-hidden="true"
      />

      <h3 className="font-serif text-2xl text-[#292820]">
        The newsroom is getting ready.
      </h3>

      <p className="mt-3 max-w-lg text-sm leading-6 text-[#77746D]">
        No public publications are available just yet.
        Be the first to start an independent publication.
      </p>
    </div>
  );
}


function FeaturedPublications({
  publications,
  isLoading,
  isError,
  isFetching,
  refetch,
}) {
  const featuredList = publications.slice(0, 6);
  const hasPublications = featuredList.length > 0;

  return (
    <section
      id="publications"
      aria-labelledby="publications-heading"
      className="scroll-mt-20 border-b border-[#E5E5E3] bg-[#FAF9F7]"
    >
      <div className="mx-auto max-w-6xl px-5 py-10 sm:px-8 sm:py-12">
        <div className="mb-7 flex flex-wrap items-center justify-between gap-4 border-b border-[#DCDAD3] pb-4">
          <h2
            id="publications-heading"
            className="font-serif text-2xl tracking-tight text-[#292820] sm:text-3xl"
          >
            Featured Publications
          </h2>

          <Link
            to="/publications"
            className="inline-flex items-center gap-1.5 border border-[#DCDAD3] bg-white px-3.5 py-2 text-[12px] font-medium text-[#292820] transition-colors hover:border-[#292820] hover:bg-[#F5F3EE] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#A64B3E]"
          >
            <span>All publications</span>
            <ArrowRight size={13} aria-hidden="true" />
          </Link>
        </div>

        {isLoading ? (
          <PublicationSkeleton />
        ) : isError && !hasPublications ? (
          <PublicationError
            onRetry={refetch}
            isRetrying={isFetching}
          />
        ) : !hasPublications ? (
          <PublicationEmptyState />
        ) : (
          <>
            {isError && (
              <p
                role="status"
                className="mb-4 text-sm text-[#A64B3E]"
              >
                We couldn&apos;t refresh the publications.
                Showing the available data.
              </p>
            )}

            <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-3">
              {featuredList.map((publication, index) => {
                const href = getPublicationHref(publication);
                const author = getPublicationAuthor(publication);
                const description = getPublicationDescription(publication);

                return (
                  <article
                    key={
                      publication.id ||
                      getPublicationSlug(publication) ||
                      index
                    }
                    className="group flex flex-col justify-between border border-[#DCDAD3] bg-white p-5 shadow-[0_1px_2px_rgba(41,40,32,0.03)] transition-all duration-200 hover:-translate-y-0.5 hover:border-[#292820]/40 hover:shadow-[0_6px_18px_-10px_rgba(41,40,32,0.12)]"
                  >
                    <div>
                      <div className="flex items-center justify-between gap-3">
                        <PublicationMark
                          publication={publication}
                          index={index}
                        />
                        <ArticleCount count={getArticleCount(publication)} />
                      </div>

                      <h3 className="mt-4 font-serif text-xl leading-snug tracking-tight text-[#292820]">
                        {href ? (
                          <Link
                            to={href}
                            className="transition-colors group-hover:text-[#A64B3E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2"
                          >
                            {publication.name || "Untitled publication"}
                          </Link>
                        ) : (
                          publication.name || "Untitled publication"
                        )}
                      </h3>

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

                      <PublicationLink publication={publication}>
                        Read publication
                      </PublicationLink>
                    </div>
                  </article>
                );
              })}
            </div>
          </>
        )}
      </div>
    </section>
  );
}

export function LandingPage() {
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

  const {
    data: featuredData,
    isLoading: featuredLoading,
    isError: featuredError,
    isFetching: featuredFetching,
    refetch: refetchFeatured,
  } = useQuery({
    queryKey: QUERY_KEY,
    queryFn: getFeaturedPublications,
    staleTime: 60 * 1000,
    gcTime: 5 * 60 * 1000,
    retry: 1,
    refetchOnWindowFocus: false,
  });

  const publications = filterPublications(
    normalizePublications(featuredData)
  );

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
              className="text-[#77746D] transition-colors hover:text-[#292820]"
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

      <main>
        <section
          aria-labelledby="hero-heading"
          className="border-b border-[#E5E5E3] bg-[#FAF9F7]"
        >
          <div className="mx-auto max-w-6xl px-5 pt-12 pb-14 sm:px-8 sm:pt-16 sm:pb-16 lg:pt-20 lg:pb-20">
            <h1
              id="hero-heading"
              className="max-w-4xl font-serif text-[42px] font-normal leading-[1.06] tracking-tight text-[#292820] sm:text-[60px] lg:text-[74px]"
            >
              Good stories deserve a place of their own.
            </h1>

            <p className="mt-6 max-w-2xl text-[15px] leading-7 text-[#77746D] sm:text-lg sm:leading-8">
              Publish your work, bring your editors together,
              and give readers a publication they can return
              to. One studio, independent newsrooms, and room
              for every voice.
            </p>

            <div className="mt-9 flex flex-wrap gap-3">
              <Link
                to={isLoggedIn ? "/dashboard" : "/register"}
                className="inline-flex items-center gap-2 bg-[#292820] px-6 py-3.5 text-[13px] font-medium text-white transition-colors hover:bg-[#A64B3E] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#A64B3E]"
              >
                {isLoggedIn
                  ? "Go to Studio"
                  : "Create your publication"}
                <ArrowRight
                  size={15}
                  aria-hidden="true"
                />
              </Link>

              <Link
                to="/publications"
                className="inline-flex items-center border border-[#DCDAD3] bg-transparent px-6 py-3.5 text-[13px] text-[#292820] transition-colors hover:border-[#292820] focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-4 focus-visible:outline-[#A64B3E]"
              >
                Browse publications
              </Link>
            </div>
          </div>
        </section>

        <FeaturedPublications
          publications={publications}
          isLoading={featuredLoading}
          isError={featuredError}
          isFetching={featuredFetching}
          refetch={refetchFeatured}
        />
      </main>

      <footer className="bg-[#FAF9F7]">
        <div className="mx-auto max-w-6xl px-5 py-5 sm:px-8">
          <p className="text-[11px] text-[#89867E]">
            © {new Date().getFullYear()} Galleonry.
  All rights reserved.
          </p>
        </div>
      </footer>
    </div>
  );
}

export default LandingPage;
