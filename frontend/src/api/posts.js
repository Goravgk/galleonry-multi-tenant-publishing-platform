
import dashboardApi from "./client";
import {
  assertListResponse,
  getListResults,
} from "./response";

const CONTENT_ENDPOINT = "/content";
const POSTS_ENDPOINT = `${CONTENT_ENDPOINT}/posts/`;
const POST_STATS_ENDPOINT = `${POSTS_ENDPOINT}stats/`;
const CATEGORIES_ENDPOINT = `${CONTENT_ENDPOINT}/categories/`;
const TAGS_ENDPOINT = `${CONTENT_ENDPOINT}/tags/`;

const getData = (response) => response.data;

const cleanParams = (params = {}) =>
  Object.fromEntries(
    Object.entries(params).filter(
      ([, value]) =>
        value !== "" &&
        value !== null &&
        value !== undefined
    )
  );

const validatePostId = (id) => {
  if (id === undefined || id === null || id === "") {
    throw new Error("Post ID is required.");
  }
};

export const listPosts = async (params = {}) => {
  const response = await dashboardApi.get(POSTS_ENDPOINT, {
    params: cleanParams(params),
  });

  return assertListResponse(getData(response), "posts");
};

export const getPostStats = async () => {
  const response = await dashboardApi.get(POST_STATS_ENDPOINT);
  return getData(response);
};

export const getPost = async (id) => {
  validatePostId(id);

  const response = await dashboardApi.get(
    `${POSTS_ENDPOINT}${encodeURIComponent(id)}/`
  );

  return getData(response);
};

export const createPost = async (payload) => {
  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new Error("A valid post payload is required.");
  }

  const response = await dashboardApi.post(
    POSTS_ENDPOINT,
    payload
  );

  return getData(response);
};

export const updatePost = async (id, payload) => {
  validatePostId(id);

  if (!payload || typeof payload !== "object" || Array.isArray(payload)) {
    throw new Error("A valid update payload is required.");
  }

  const response = await dashboardApi.patch(
    `${POSTS_ENDPOINT}${encodeURIComponent(id)}/`,
    payload
  );

  return getData(response);
};

export const deletePost = async (id) => {
  validatePostId(id);

  await dashboardApi.delete(
    `${POSTS_ENDPOINT}${encodeURIComponent(id)}/`
  );

  return id;
};

export const publishPost = async (id) => {
  return updatePost(id, {
    status: "published",
    published_at: new Date().toISOString(),
  });
};

export const schedulePost = async (id, publishedAt) => {
  validatePostId(id);

  if (!publishedAt || Number.isNaN(Date.parse(publishedAt))) {
    throw new Error("A valid publication datetime is required.");
  }

  if (Date.parse(publishedAt) <= Date.now()) {
    throw new Error("Scheduled publication must be in the future.");
  }

  return updatePost(id, {
    status: "published",
    published_at: publishedAt,
  });
};

export const archivePost = async (id) => {
  return updatePost(id, { status: "archived" });
};

export const listCategories = async () => {
  const response = await dashboardApi.get(CATEGORIES_ENDPOINT);
  return getListResults(getData(response), "categories");
};

export const createCategory = async (name) => {
  if (!name?.trim()) {
    throw new Error("Category name is required.");
  }

  const response = await dashboardApi.post(CATEGORIES_ENDPOINT, {
    name: name.trim(),
  });

  return getData(response);
};

export const listTags = async () => {
  const response = await dashboardApi.get(TAGS_ENDPOINT);
  return getListResults(getData(response), "tags");
};

export const createTag = async (name) => {
  if (!name?.trim()) {
    throw new Error("Tag name is required.");
  }

  const response = await dashboardApi.post(TAGS_ENDPOINT, {
    name: name.trim(),
  });

  return getData(response);
};

export const postsApi = {
  listPosts,
  getPostStats,
  getPost,
  createPost,
  updatePost,
  deletePost,
  publishPost,
  schedulePost,
  archivePost,
  listCategories,
  createCategory,
  listTags,
  createTag,
};

export default postsApi;
