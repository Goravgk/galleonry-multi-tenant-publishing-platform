export function getAuthorDisplay(post) {
  const author = post?.author;

  if (typeof post?.author_name === "string" && post.author_name.trim()) {
    return authorNameOrEmpty(post.author_name);
  }

  if (typeof author === "string") {
    return authorNameOrEmpty(author);
  }

  const displayName =
    author?.display_name ||
    author?.full_name ||
    [author?.first_name, author?.last_name]
      .filter(Boolean)
      .join(" ")
      .trim();

  return authorNameOrEmpty(displayName);
}

function authorNameOrEmpty(value) {
  const name = typeof value === "string" ? value.trim() : "";
  return name.toLowerCase() === "editorial team" ? "" : name;
}

export function getCategoryName(post) {
  return typeof post?.category === "string"
    ? post.category
    : post?.category?.name || "";
}

export function formatPublishedDate(value, options = {}) {
  if (!value) return "";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "";

  return new Intl.DateTimeFormat("en-US", {
    month: options.month || "short",
    day: "numeric",
    year: options.year || "numeric",
  }).format(date);
}

export function getReadTime(post) {
  const provided = post?.reading_time ?? post?.read_time;

  if (typeof provided === "number" && Number.isFinite(provided)) {
    return `${Math.max(1, Math.round(provided))} min read`;
  }

  if (typeof provided === "string" && provided.trim()) {
    return /\bread\b/i.test(provided)
      ? provided.trim()
      : `${provided.trim()} min read`;
  }

  const source =
    post?.content_html ||
    post?.content ||
    post?.excerpt ||
    post?.title ||
    "";
  const wordCount = String(source)
    .replace(/<[^>]*>/g, " ")
    .trim()
    .split(/\s+/)
    .filter(Boolean).length;

  return `${Math.max(1, Math.ceil(wordCount / 200))} min read`;
}
