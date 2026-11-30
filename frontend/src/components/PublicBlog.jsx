import { Link } from "react-router";

import {
  FONT_PAIRINGS,
  HEADER_STYLES,
  SURFACE_TONES,
} from "../utils/themePresets";

const DEFAULT_PUBLIC_THEME = {
  primary_color: "#0f172a",
  accent_color: "#2563eb",
  background_color: "#ffffff",
  text_color: "#1e293b",
  heading_font: "Inter",
  body_font: "Inter",
};

const FONT_FAMILIES = {
  Newsreader: '"Newsreader", Georgia, serif',
  Inter: '"Inter", sans-serif',
  Monospace: "ui-monospace, SFMono-Regular, Menlo, monospace",
};

function safeColor(value, fallback) {
  return /^#[0-9a-f]{3}(?:[0-9a-f]{3})?$/i.test(value || "")
    ? value
    : fallback;
}

function getThemeTokens(themeConfig = {}) {
  const theme = {
    ...DEFAULT_PUBLIC_THEME,
    ...themeConfig,
  };
  const surface = SURFACE_TONES.find(
    (tone) => tone.id === theme.surface_tone
  );
  const pairing = FONT_PAIRINGS.find(
    (font) => font.id === theme.font_pairing
  );
  const headerStyle = HEADER_STYLES.some(
    (style) => style.id === theme.header_style
  )
    ? theme.header_style
    : "centered";

  return {
    background: safeColor(
      surface?.bg || theme.background_color,
      DEFAULT_PUBLIC_THEME.background_color
    ),
    cardBackground: safeColor(
      surface?.cardBg || theme.background_color,
      DEFAULT_PUBLIC_THEME.background_color
    ),
    text: safeColor(
      surface?.text || theme.text_color,
      DEFAULT_PUBLIC_THEME.text_color
    ),
    muted: surface?.muted || "#64748b",
    border: safeColor(surface?.border, "#e2e8f0"),
    primary: safeColor(
      theme.primary_color,
      DEFAULT_PUBLIC_THEME.primary_color
    ),
    accent: safeColor(
      theme.accent_color,
      DEFAULT_PUBLIC_THEME.accent_color
    ),
    headingFont:
      pairing?.headingFont ||
      FONT_FAMILIES[theme.heading_font] ||
      FONT_FAMILIES.Inter,
    bodyFont:
      pairing?.bodyFont ||
      FONT_FAMILIES[theme.body_font] ||
      FONT_FAMILIES.Inter,
    headerStyle,
  };
}

function formatPublishedDate(value) {
  if (!value) return "";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "";

  return new Intl.DateTimeFormat("en", {
    dateStyle: "medium",
  }).format(date);
}

export function PublicBlogTheme({ theme, children }) {
  const tokens = getThemeTokens(theme);

  return (
    <div
      style={{
        backgroundColor: tokens.background,
        color: tokens.text,
        fontFamily: tokens.bodyFont,
      }}
      className="min-h-full"
    >
      {children}
    </div>
  );
}

export function PublicBlogMasthead({
  publicationName,
  tagline,
  logoUrl,
  theme,
}) {
  const tokens = getThemeTokens(theme);
  const isCentered = tokens.headerStyle === "centered";
  const isMinimal = tokens.headerStyle === "minimal";

  return (
    <header
      style={{ borderColor: tokens.border }}
      className={`border-b ${
        isMinimal ? "px-5 py-3" : "px-6 py-8"
      }`}
    >
      {tokens.headerStyle === "left-aligned" && (
        <div
          style={{ backgroundColor: tokens.accent }}
          className="-mx-6 -mt-8 mb-6 h-2"
        />
      )}

      <div
        className={`mx-auto flex max-w-5xl items-center gap-4 ${
          isCentered
            ? "flex-col text-center"
            : "flex-row text-left"
        }`}
      >
        {logoUrl ? (
          <img
            src={logoUrl}
            alt={`${publicationName} logo`}
            className="h-14 w-14 shrink-0 rounded object-cover"
          />
        ) : (
          <span
            style={{ backgroundColor: tokens.accent }}
            className="flex h-14 w-14 shrink-0 items-center justify-center rounded font-serif text-2xl text-white"
            aria-hidden="true"
          >
            {(publicationName || "P").charAt(0).toUpperCase()}
          </span>
        )}

        <div className={isMinimal ? "min-w-0" : ""}>
          <h1
            style={{
              color: tokens.primary,
              fontFamily: tokens.headingFont,
            }}
            className={`font-semibold tracking-tight ${
              isMinimal ? "text-lg" : "text-3xl"
            }`}
          >
            {publicationName || "Your Publication"}
          </h1>

          {tagline && (
            <p
              style={{ color: tokens.muted }}
              className={`mt-1 ${
                isMinimal
                  ? "text-xs"
                  : "mx-auto max-w-2xl text-sm leading-relaxed"
              }`}
            >
              {tagline}
            </p>
          )}
        </div>
      </div>
    </header>
  );
}

export function PublicBlogPostCard({
  post,
  publicationSlug,
  theme,
  preview = false,
}) {
  const tokens = getThemeTokens(theme);
  const categoryName =
    typeof post.category === "string"
      ? post.category
      : post.category?.name;
  const publishedDate = formatPublishedDate(post.published_at);

  const content = (
    <>
      {post.cover_image_url && (
        <img
          src={post.cover_image_url}
          alt=""
          loading="lazy"
          className="aspect-[16/9] w-full object-cover"
        />
      )}

      <div className="p-5">
        {categoryName && (
          <p
            style={{ color: tokens.accent }}
            className="font-mono text-[10px] uppercase tracking-wider"
          >
            {categoryName}
          </p>
        )}

        <h2
          style={{
            color: tokens.primary,
            fontFamily: tokens.headingFont,
          }}
          className="mt-2 text-xl font-medium leading-snug"
        >
          {post.title}
        </h2>

        {post.excerpt && (
          <p
            style={{ color: tokens.muted }}
            className="mt-2 text-sm leading-relaxed"
          >
            {post.excerpt}
          </p>
        )}

        <div
          style={{ color: tokens.muted }}
          className="mt-4 flex flex-wrap items-center gap-x-2 gap-y-1 text-xs"
        >
          {post.author?.display_name && (
            <span>{post.author.display_name}</span>
          )}
          {post.author?.display_name && publishedDate && (
            <span aria-hidden="true">·</span>
          )}
          {publishedDate && <time dateTime={post.published_at}>{publishedDate}</time>}
        </div>
      </div>
    </>
  );

  const className =
    "block w-full min-w-0 overflow-hidden rounded border transition-colors";

  if (preview || !publicationSlug || !post.slug) {
    return (
      <article
        style={{
          backgroundColor: tokens.cardBackground,
          borderColor: tokens.border,
        }}
        className={className}
      >
        {content}
      </article>
    );
  }

  return (
    <Link
      to={`/blog/${encodeURIComponent(publicationSlug)}/${encodeURIComponent(post.slug)}`}
      style={{
        backgroundColor: tokens.cardBackground,
        borderColor: tokens.border,
      }}
      className={`${className} hover:shadow-sm`}
    >
      {content}
    </Link>
  );
}

export function PublicBlogReader({
  publication,
  posts = [],
  theme,
  publicationName,
  tagline,
  logoUrl,
  preview = false,
  isLoading = false,
  error = null,
}) {
  const actualTheme = theme || publication?.theme_config || {};
  const tokens = getThemeTokens(actualTheme);
  const name = publicationName ?? publication?.name;
  const description = tagline ?? publication?.description;
  const logo = logoUrl ?? publication?.logo_url;

  return (
    <PublicBlogTheme theme={actualTheme}>
      <div className="min-h-full">
        <PublicBlogMasthead
          publicationName={name}
          tagline={description}
          logoUrl={logo}
          theme={actualTheme}
        />

        <main className="mx-auto max-w-5xl px-5 py-8 sm:px-8">
          <h2
            style={{
              color: tokens.primary,
              fontFamily: tokens.headingFont,
            }}
            className="mb-5 text-xl font-medium"
          >
            Latest stories
          </h2>

          {isLoading ? (
            <p style={{ color: tokens.muted }} role="status">
              Loading published stories...
            </p>
          ) : error ? (
            <p className="text-sm text-red-700" role="alert">
              Published stories could not be loaded.
            </p>
          ) : posts.length === 0 ? (
            <div
              style={{
                borderColor: tokens.border,
                color: tokens.muted,
              }}
              className="rounded border border-dashed p-8 text-center text-sm"
            >
              No published stories yet.
            </div>
          ) : (
            <div
              className={
                preview
                  ? "grid grid-cols-1 gap-5"
                  : "grid gap-5 sm:grid-cols-2"
              }
            >
              {posts.map((post) => (
                <PublicBlogPostCard
                  key={post.id || post.slug}
                  post={post}
                  publicationSlug={publication?.slug}
                  theme={actualTheme}
                  preview={preview}
                />
              ))}
            </div>
          )}
        </main>
      </div>
    </PublicBlogTheme>
  );
}

export function PublicBlogArticle({
  publication,
  post,
}) {
  const theme = publication?.theme_config || {};
  const tokens = getThemeTokens(theme);
  const publishedDate = formatPublishedDate(post.published_at);

  return (
    <PublicBlogTheme theme={theme}>
      <PublicBlogMasthead
        publicationName={publication?.name}
        tagline={publication?.description}
        logoUrl={publication?.logo_url}
        theme={theme}
      />

      <main className="mx-auto max-w-3xl px-5 py-8 sm:px-8">
        <Link
          to={`/blog/${encodeURIComponent(publication.slug)}`}
          style={{ color: tokens.accent }}
          className="text-sm font-medium hover:underline"
        >
          ← All stories
        </Link>

        <article className="mt-8">
          {post.category?.name && (
            <p
              style={{ color: tokens.accent }}
              className="font-mono text-xs uppercase tracking-wider"
            >
              {post.category.name}
            </p>
          )}

          <h1
            style={{
              color: tokens.primary,
              fontFamily: tokens.headingFont,
            }}
            className="mt-3 text-4xl font-semibold leading-tight"
          >
            {post.title}
          </h1>

          {post.excerpt && (
            <p
              style={{ color: tokens.muted }}
              className="mt-4 text-lg leading-relaxed"
            >
              {post.excerpt}
            </p>
          )}

          {publishedDate && (
            <time
              dateTime={post.published_at}
              style={{ color: tokens.muted }}
              className="mt-4 block text-sm"
            >
              {publishedDate}
            </time>
          )}

          {post.cover_image_url && (
            <img
              src={post.cover_image_url}
              alt=""
              className="mt-8 max-h-[32rem] w-full rounded object-cover"
            />
          )}

          <div
            className="prose prose-lg mt-8 max-w-none"
            dangerouslySetInnerHTML={{
              __html: post.content_html || "",
            }}
          />
        </article>
      </main>
    </PublicBlogTheme>
  );
}
