import { useEffect, useMemo, useRef, useState } from "react";
import {
  Link,
  Outlet,
  useNavigate,
  useParams,
  useSearchParams,
} from "react-router";
import { useQuery } from "@tanstack/react-query";
import {
  Check,
  LoaderCircle,
  Search,
  Share2,
  X,
} from "lucide-react";

import {
  getPublicPublication,
  getPublicTaxonomies,
} from "../api/public";
import { useAuth } from "../context/AuthContextValue";

const EDITORIAL_COLORS = {
  background: "#FAF9F6",
  text: "#1A1A1A",
  muted: "#6B6860",
  rule: "#E5E2DC",
  accent: "#B91C1C",
};

const EDITORIAL_FONTS = {
  heading: "'Newsreader', 'Lora', Georgia, serif",
  body: "'Inter', 'Geist', sans-serif",
};

const FONT_STACK_MAP = {
  Inter: "'Inter', 'Geist', system-ui, sans-serif",
  Newsreader: "'Newsreader', 'Lora', Georgia, serif",
  Lora: "'Lora', 'Newsreader', Georgia, serif",
  "JetBrains Mono": "'JetBrains Mono', 'Fira Code', monospace",
  "Fira Code": "'Fira Code', 'JetBrains Mono', monospace",
  serif: "'Newsreader', 'Lora', Georgia, serif",
  sans: "'Inter', 'Geist', system-ui, sans-serif",
  mono: "'JetBrains Mono', 'Fira Code', monospace",
};

function resolveFontStack(fontValue, fallback) {
  if (!fontValue || typeof fontValue !== "string") return fallback;
  return FONT_STACK_MAP[fontValue] || `'${fontValue}', ${fallback}`;
}

function resolvePublicationTheme(publication) {
  const raw =
    publication?.theme_config ??
    publication?.theme ??
    {};

  const safeRaw =
    raw && typeof raw === "object" && !Array.isArray(raw)
      ? raw
      : {};

  const bg = safeRaw.background_color || EDITORIAL_COLORS.background;
  const text = safeRaw.text_color || EDITORIAL_COLORS.text;
  const primary = safeRaw.primary_color || text;
  const accent = safeRaw.accent_color || EDITORIAL_COLORS.accent;
  const headingFont = resolveFontStack(safeRaw.heading_font, EDITORIAL_FONTS.heading);
  const bodyFont = resolveFontStack(safeRaw.body_font, EDITORIAL_FONTS.body);

  return {
    ...safeRaw,
    cssVars: {
      "--pub-bg": bg,
      "--pub-surface": bg,
      "--pub-text": text,
      "--pub-muted": EDITORIAL_COLORS.muted,
      "--pub-border": EDITORIAL_COLORS.rule,
      "--pub-primary": primary,
      "--pub-accent": accent,
      "--pub-font-heading": headingFont,
      "--pub-font-body": bodyFont,
    },
  };
}

function normalizeCategorySlug(category) {
  return category.slug || category.name;
}

function resolveRssFeedUrl(slug) {
  const rawApiBase = (import.meta.env.VITE_API_BASE_URL || "/api").replace(/\/+$/, "");
  const apiBase = rawApiBase.endsWith("/api") ? rawApiBase : `${rawApiBase}/api`;
  return `${apiBase}/public/${encodeURIComponent(slug)}/rss/`;
}

export function PublicBlogLayout() {
  const { slug, postSlug } = useParams();
  const navigate = useNavigate();
  const { user, isAuthenticated } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const isPostDetail = Boolean(postSlug);
  const isCreatorAuthenticated = Boolean(isAuthenticated || user);
  const activeCategory = searchParams.get("category") || "";
  const queryValue =
    searchParams.get("q") ||
    searchParams.get("search") ||
    "";

  const [searchInput, setSearchInput] = useState(queryValue);
  const [previousQueryValue, setPreviousQueryValue] =
    useState(queryValue);
  const [isSearchOpen, setIsSearchOpen] =
    useState(Boolean(queryValue));
  const [copied, setCopied] = useState(false);
  const searchInputRef = useRef(null);
  const shareResetTimeoutRef = useRef(null);

  if (queryValue !== previousQueryValue) {
    setPreviousQueryValue(queryValue);
    setSearchInput(queryValue);
  }

  const {
    data: publication,
    isLoading,
    isError,
    error,
  } = useQuery({
    queryKey: ["public-publication", slug],
    queryFn: () => getPublicPublication(slug),
    enabled: Boolean(slug),
    retry: false,
    staleTime: 60 * 1000,
  });

  const {
    data: taxonomies = { categories: [], tags: [] },
    isLoading: isTaxonomiesLoading,
    isError: isTaxonomiesError,
  } = useQuery({
    queryKey: ["public-taxonomies", slug],
    queryFn: () => getPublicTaxonomies(slug),
    enabled: Boolean(slug),
    staleTime: 60 * 1000,
  });

  const categories = Array.isArray(taxonomies.categories)
    ? taxonomies.categories
    : [];
  const tags = Array.isArray(taxonomies.tags)
    ? taxonomies.tags
    : [];

  const theme = useMemo(
    () => resolvePublicationTheme(publication),
    [publication]
  );

  const name = publication?.name || "";
  const description = publication?.description || "";
  const rssFeedUrl = slug ? resolveRssFeedUrl(slug) : "";
  const layoutStyle = {
    ...theme.cssVars,
    backgroundColor: "var(--pub-bg)",
    color: "var(--pub-text)",
    fontFamily: "var(--pub-font-body)",
  };

  useEffect(() => {
    if (publication) {
      document.title = postSlug
        ? `${postSlug} | ${name}`
        : name;
    }
  }, [name, postSlug, publication]);

  useEffect(() => {
    if (!publication || !rssFeedUrl) return undefined;

    const linkEl = document.createElement("link");
    linkEl.rel = "alternate";
    linkEl.type = "application/rss+xml";
    linkEl.title = `${name} RSS Feed`;
    linkEl.href = rssFeedUrl;
    document.head.appendChild(linkEl);

    return () => {
      document.head.removeChild(linkEl);
    };
  }, [name, publication, rssFeedUrl]);

  useEffect(() => {
    if (isSearchOpen) {
      searchInputRef.current?.focus();
    }
  }, [isSearchOpen]);

  useEffect(
    () => () => {
      if (shareResetTimeoutRef.current) {
        window.clearTimeout(shareResetTimeoutRef.current);
      }
    },
    []
  );
  const handleShare = async () => {
    try {
      await navigator.clipboard.writeText(
        `${window.location.origin}/blog/${slug}`
      );
    } catch (error) {
      console.error("Could not copy the publication link.", error);
      return;
    }

    setCopied(true);
    if (shareResetTimeoutRef.current) {
      window.clearTimeout(shareResetTimeoutRef.current);
    }
    shareResetTimeoutRef.current = window.setTimeout(() => {
      setCopied(false);
      shareResetTimeoutRef.current = null;
    }, 2000);
  };

  const clearSearchQuery = () => {
    setSearchInput("");

    const next = new URLSearchParams(searchParams);
    next.delete("q");
    next.delete("search");
    next.delete("page");
    setSearchParams(next);
  };

  const handleSearchToggle = () => {
    if (!isSearchOpen) {
      setIsSearchOpen(true);
      return;
    }

    if (searchInput.trim().length > 0) {
      clearSearchQuery();
      searchInputRef.current?.focus();
      return;
    }

    setSearchInput("");
    setIsSearchOpen(false);
  };

  const handleSearchKeyDown = (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      clearSearchQuery();
      setIsSearchOpen(false);
    }
  };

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

  const handleSearchSubmit = (event) => {
    event.preventDefault();

    const next = new URLSearchParams(searchParams);
    const trimmed = searchInput.trim();

    next.delete("search");
    next.delete("page");

    if (trimmed) {
      next.set("q", trimmed);
    } else {
      next.delete("q");
    }

    navigate({
      pathname: `/blog/${encodeURIComponent(slug)}/search`,
      search: next.toString() ? `?${next.toString()}` : "",
    });
  };

  if (isLoading) {
    return (
      <div
        className="flex min-h-screen items-center justify-center"
        style={{
          backgroundColor: EDITORIAL_COLORS.background,
          color: EDITORIAL_COLORS.muted,
        }}
        role="status"
      >
        <LoaderCircle className="mr-2 h-5 w-5 animate-spin" />
        Loading publication...
      </div>
    );
  }

  if (isError || !publication) {
    const is404 = error?.response?.status === 404;

    return (
      <main
        className="flex min-h-screen items-center justify-center px-6 py-12"
        style={{
          backgroundColor: EDITORIAL_COLORS.background,
          color: EDITORIAL_COLORS.text,
        }}
      >
        <div className="w-full max-w-md space-y-3">
          <span className="font-mono text-xs uppercase tracking-wider text-[#6B6860]">
            {is404 ? "ERROR 404" : "UNAVAILABLE"}
          </span>
          <h1
            className="text-3xl"
            style={{ fontFamily: EDITORIAL_FONTS.heading }}
          >
            {is404
              ? "Publication not found"
              : "Unable to load publication"}
          </h1>
          <p className="text-sm leading-relaxed text-[#6B6860]">
            This publication may have been moved, deactivated,
            or the URL may be incorrect.
          </p>
          <Link
            to="/"
            className="inline-flex border-b border-[#1A1A1A] pb-1 text-sm font-medium"
          >
            Go to workspace
          </Link>
        </div>
      </main>
    );
  }

  const currentDate = new Intl.DateTimeFormat("en-US", {
    weekday: "long",
    month: "long",
    day: "numeric",
    year: "numeric",
  }).format(new Date());
  return (
    <div
      id="public-reader"
      style={layoutStyle}
      className="flex h-dvh flex-col overflow-x-hidden overflow-y-auto"
    >
      <div
        className="border-b"
        style={{ borderColor: "var(--pub-border)" }}
      >
        <div className="mx-auto flex min-h-10 max-w-6xl items-center justify-between gap-4 px-5 text-[10px] uppercase tracking-[0.12em] sm:text-xs">
          {isPostDetail ? (
            <Link
              to={`/blog/${encodeURIComponent(slug)}`}
              className="truncate text-lg font-medium normal-case tracking-normal text-[#1A1A1A] hover:text-[#6B6860]"
              style={{ fontFamily: "var(--pub-font-heading)" }}
            >
              {name}
            </Link>
          ) : (
            <span className="truncate text-[#6B6860]">{currentDate}</span>
          )}
          <div className="flex shrink-0 items-center gap-4">
            <Link
              to={isCreatorAuthenticated ? "/dashboard" : "/login"}
              className="font-medium text-[#1A1A1A] hover:underline"
            >
              {isCreatorAuthenticated ? "Dashboard" : "Creator Login"}
            </Link>
            <button
              type="button"
              onClick={handleShare}
              id="subscribe"
              className="inline-flex items-center gap-1.5 px-3 py-1.5 font-semibold normal-case tracking-normal text-white transition-opacity hover:opacity-90 sm:px-4"
              style={{ backgroundColor: "var(--pub-primary)" }}
            >
              {copied ? (
                <>
                  <Check className="h-3.5 w-3.5" />
                  Copied!
                </>
              ) : (
                <>
                  <Share2 className="h-3.5 w-3.5" />
                  Share
                </>
              )}
            </button>
          </div>
        </div>
      </div>

      {!isPostDetail && (
        <>
          <header
            className="border-b px-5 py-5 text-center sm:py-7"
            style={{ borderColor: "var(--pub-border)" }}
          >
            <Link
              to={`/blog/${encodeURIComponent(slug)}`}
              className="inline-block max-w-full"
            >
              <h1
                className="truncate text-3xl font-semibold tracking-tight sm:text-4xl"
                style={{
                  fontFamily: "var(--pub-font-heading)",
                  color: "var(--pub-text)",
                }}
              >
                {name}
              </h1>
              {description && (
                <p className="mx-auto mt-1 max-w-2xl truncate text-xs text-[#6B6860] sm:text-sm">
                  {description}
                </p>
              )}
            </Link>
          </header>

          <nav
            aria-label="Publication sections"
            className="border-b"
            style={{ borderColor: "var(--pub-border)" }}
          >
            <div className="mx-auto flex max-w-6xl items-center gap-5 px-5">
              <div className="flex min-w-0 flex-1 items-center gap-5 overflow-x-auto">
                <button
                  type="button"
                  aria-current={!activeCategory ? "page" : undefined}
                  onClick={() => updateCategory("")}
                  className={`shrink-0 border-b-2 py-3 text-xs font-semibold transition-colors ${
                    !activeCategory
                      ? "border-[#B91C1C] text-[#1A1A1A]"
                      : "border-transparent text-[#6B6860] hover:text-[#1A1A1A]"
                  }`}
                >
                  All Dispatches
                </button>
                {categories.map((category) => {
                  const categorySlug =
                    normalizeCategorySlug(category);
                  const isSelected =
                    activeCategory === categorySlug;

                  return (
                    <button
                      key={category.id || categorySlug}
                      type="button"
                      aria-current={isSelected ? "page" : undefined}
                      onClick={() =>
                        updateCategory(
                          isSelected ? "" : categorySlug
                        )
                      }
                      className={`shrink-0 border-b-2 py-3 text-xs font-semibold transition-colors ${
                        isSelected
                          ? "border-[#B91C1C] text-[#1A1A1A]"
                          : "border-transparent text-[#6B6860] hover:text-[#1A1A1A]"
                      }`}
                    >
                      {category.name}
                    </button>
                  );
                })}
                {isTaxonomiesLoading && (
                  <span
                    className="h-3 w-16 shrink-0 animate-pulse bg-[#E5E2DC]"
                    aria-label="Loading categories"
                  />
                )}
                {isTaxonomiesError && (
                  <span
                    role="status"
                    className="shrink-0 text-[10px] text-[#6B6860]"
                  >
                    Sections unavailable
                  </span>
                )}
              </div>

              <button
                type="button"
                aria-label={
                  isSearchOpen
                    ? searchInput.trim()
                      ? "Clear search"
                      : "Close search"
                    : "Open search"
                }
                aria-expanded={isSearchOpen}
                onClick={handleSearchToggle}
                className="shrink-0 py-3 text-[#1A1A1A] hover:text-[#6B6860]"
              >
                {isSearchOpen ? (
                  <X className="h-4 w-4" />
                ) : (
                  <Search className="h-4 w-4" />
                )}
              </button>
            </div>

            {isSearchOpen && (
              <form
                onSubmit={handleSearchSubmit}
                className="mx-auto flex max-w-6xl items-center gap-3 border-t px-5 py-3"
                style={{ borderColor: "var(--pub-border)" }}
              >
                <Search className="h-4 w-4 shrink-0 text-[#6B6860]" />
                <input
                  ref={searchInputRef}
                  type="search"
                  value={searchInput}
                  onChange={(event) =>
                    setSearchInput(event.target.value)
                  }
                  onKeyDown={handleSearchKeyDown}
                  placeholder={`Search ${name}`}
                  aria-label="Search dispatches"
                  className="min-w-0 flex-1 bg-transparent text-sm outline-none placeholder:text-[#8A867E]"
                />
                <button
                  type="submit"
                  className="text-xs font-semibold text-[#1A1A1A] hover:underline"
                >
                  Search
                </button>
              </form>
            )}
          </nav>
        </>
      )}

      <main className="mx-auto w-full max-w-6xl flex-1">
        <Outlet
          context={{
            publication,
            theme,
            categories,
            tags,
          }}
        />
      </main>

      <footer
        className="mt-12 border-t"
        style={{
          borderColor: "var(--pub-border)",
          color: "var(--pub-muted)",
        }}
      >
        <div className="mx-auto flex max-w-6xl flex-col items-start justify-between gap-3 px-5 py-6 sm:flex-row sm:items-center">
          <div>
            <span
              className="text-lg"
              style={{
                fontFamily: "var(--pub-font-heading)",
                color: "var(--pub-text)",
              }}
            >
              {name}
            </span>
            <span className="ml-3 text-xs">
              © {new Date().getFullYear()} {name}
            </span>
          </div>
        </div>
      </footer>
    </div>
  );
}

export default PublicBlogLayout;
