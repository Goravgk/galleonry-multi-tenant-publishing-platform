import { publicApi } from "./client";
import { getListResults } from "./response";

const requireValue = (value, label) => {
  if (typeof value !== "string" || !value.trim()) {
    throw new Error(`${label} is required.`);
  }

  return value.trim();
};

const pubBase = (slug) =>
  `/${encodeURIComponent(
    requireValue(slug, "Publication slug")
  )}`;

const optionalString = (value) =>
  typeof value === "string" ? value.trim() : "";

export async function getFeaturedPublications() {
  const { data } = await publicApi.get("/featured/");

  if (Array.isArray(data)) {
    return {
      results: data,
      count: data.length,
    };
  }

  const results = Array.isArray(data?.results)
    ? data.results
    : getListResults(data, "publications");

  return {
    results,
    count:
      typeof data?.count === "number"
        ? data.count
        : results.length,
  };
}

export async function getPublicPublication(slug) {
  const { data } = await publicApi.get(`${pubBase(slug)}/`);

  return data;
}

export async function getPublicTaxonomies(slug) {
  const { data } = await publicApi.get(
    `${pubBase(slug)}/taxonomies/`
  );

  return {
    categories: Array.isArray(data?.categories)
      ? data.categories
      : [],

    tags: Array.isArray(data?.tags)
      ? data.tags
      : [],
  };
}

export async function listPublicCategories(slug) {
  const data = await getPublicTaxonomies(slug);

  return data.categories;
}

export async function listPublicTags(slug) {
  const data = await getPublicTaxonomies(slug);

  return data.tags;
}

export async function listPublicPosts(slug, params = {}) {
  const queryParams = {};

  const search = optionalString(
    params.search || params.q
  );

  const category = optionalString(params.category);
  const tag = optionalString(params.tag);

  if (search) {
    queryParams.q = search;
  }

  if (category) {
    queryParams.category = category;
  }

  if (tag) {
    queryParams.tag = tag;
  }

  const page = Number(params.page);

  if (Number.isInteger(page) && page > 0) {
    queryParams.page = page;
  }

  const pageSize = Number(params.page_size);

  if (
    Number.isInteger(pageSize) &&
    pageSize > 0 &&
    pageSize <= 50
  ) {
    queryParams.page_size = pageSize;
  }

  const { data } = await publicApi.get(
    `${pubBase(slug)}/posts/`,
    {
      params: queryParams,
    }
  );

  if (Array.isArray(data)) {
    return {
      results: data,
      count: data.length,
      next: null,
      previous: null,
    };
  }

  const results = getListResults(data, "posts");

  return {
    results,

    count:
      typeof data?.count === "number"
        ? data.count
        : results.length,

    next: data?.next || null,

    previous: data?.previous || null,
  };
}

export async function getPublicPost(slug, postSlug) {
  const safePostSlug = encodeURIComponent(
    requireValue(postSlug, "Post slug")
  );

  const { data } = await publicApi.get(
    `${pubBase(slug)}/posts/${safePostSlug}/`
  );

  return data;
}

export async function reportPublicPost(
  slug,
  postSlug,
  payload
) {
  const safePostSlug = encodeURIComponent(
    requireValue(postSlug, "Post slug")
  );

  if (
    !payload ||
    typeof payload !== "object" ||
    Array.isArray(payload)
  ) {
    throw new Error("Report payload is required.");
  }

  const { data } = await publicApi.post(
    `${pubBase(slug)}/posts/${safePostSlug}/report/`,
    payload
  );

  return data;
}

export const publicContentApi = {
  getFeaturedPublications,
  getPublicPublication,
  getPublicTaxonomies,
  listPublicPosts,
  getPublicPost,
  reportPublicPost,
};

export const publicBlogApi = {
  getFeaturedPublications,
  getPublicPublication,
  getPublicTaxonomies,
  listPublicPosts,
  getPublicPost,
  listPublicCategories,
  listPublicTags,
  reportPublicPost,
};

export default publicContentApi;
