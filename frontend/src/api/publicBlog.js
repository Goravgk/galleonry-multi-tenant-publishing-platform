import { publicApi } from "./client";
import { assertListResponse } from "./response";

function getPublicationPath(slug) {
  if (!slug) {
    throw new Error("Publication slug is required.");
  }

  return `/${encodeURIComponent(slug)}`;
}

export async function getPublicPublication(slug) {
  const { data } = await publicApi.get(
    `${getPublicationPath(slug)}/`
  );

  return data;
}

export async function listPublicPosts(slug, params = {}) {
  const { data } = await publicApi.get(
    `${getPublicationPath(slug)}/posts/`,
    { params }
  );

  return assertListResponse(data, "public posts");
}

export async function getPublicPost(slug, postSlug) {
  if (!postSlug) {
    throw new Error("Post slug is required.");
  }

  const { data } = await publicApi.get(
    `${getPublicationPath(slug)}/posts/${encodeURIComponent(postSlug)}/`
  );

  return data;
}
