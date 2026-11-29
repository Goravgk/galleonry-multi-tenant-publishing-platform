
import { dashboardApi } from "./client";


async function list() {
  const { data } = await dashboardApi.get("/publications/");

  if (Array.isArray(data?.results)) {
    return data.results;
  }

  if (Array.isArray(data)) {
    return data;
  }

  return [];
}
async function create(payload) {
  if (!payload?.name?.trim()) {
    throw new Error("Publication name is required.");
  }

  const { data } = await dashboardApi.post(
    "/publications/",
    payload
  );

  return data;
}

async function getBySlug(slug) {
  if (!slug) {
    throw new Error("Publication slug is required.");
  }

  const { data } = await dashboardApi.get(
    `/publications/${encodeURIComponent(slug)}/`,
    {
      headers: {
        "X-Publication-Slug": slug,
      },
    }
  );

  return data;
}

async function update(slug, payload) {
  if (!slug) {
    throw new Error("Publication slug is required.");
  }

  const { data } = await dashboardApi.patch(
    `/publications/${encodeURIComponent(slug)}/`,
    payload,
    {
      headers: {
        "X-Publication-Slug": slug,
      },
    }
  );

  return data;
}

async function remove(slug) {
  if (!slug) {
    throw new Error("Publication slug is required.");
  }

  await dashboardApi.delete(
    `/publications/${encodeURIComponent(slug)}/`,
    {
      headers: {
        "X-Publication-Slug": slug,
      },
    }
  );
}

export const publicationsApi = {
  list,
  create,
  getBySlug,
  update,
  remove,
};

export default publicationsApi;
