const KNOWN_STATUSES = new Set([
  "draft",
  "published",
  "scheduled",
  "archived",
]);

export function getPostStatus(post) {
  const status =
    typeof post?.status === "string"
      ? post.status.toLowerCase()
      : "";

  if (status === "published" && post.published_at) {
    const publishedAt = new Date(post.published_at);

    if (
      !Number.isNaN(publishedAt.getTime()) &&
      publishedAt > new Date()
    ) {
      return "scheduled";
    }
  }

  if (KNOWN_STATUSES.has(status)) {
    return status;
  }

  if (post?.is_archived) {
    return "archived";
  }

  if (post?.published_at) {
    const publishedAt = new Date(post.published_at);

    if (
      !Number.isNaN(publishedAt.getTime()) &&
      publishedAt > new Date()
    ) {
      return "scheduled";
    }

    return "published";
  }

  return "draft";
}
