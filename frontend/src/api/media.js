
import dashboardApi from "./client";
import { getListResults } from "./response";

const MEDIA_ENDPOINT = "/content/media/";
const MEDIA_SIGNATURE_ENDPOINT = `${MEDIA_ENDPOINT}signature/`;
const getData = (response) => response.data;


export const getCloudinarySignature = async (params = {}) => {
  const response = await dashboardApi.post(
    MEDIA_SIGNATURE_ENDPOINT,
    params
  );

  const data = getData(response);

  if (
    !data ||
    !data.cloud_name ||
    !data.api_key ||
    !data.timestamp ||
    !data.signature
  ) {
    throw new Error(
      "Invalid Cloudinary upload signature response."
    );
  }

  return data;
};


export const createMediaRecord = async (payload) => {
  if (!payload || typeof payload.public_id !== "string" || !payload.public_id) {
    throw new Error("A Cloudinary public ID is required.");
  }

  const response = await dashboardApi.post(
    MEDIA_ENDPOINT,
    {
      public_id: payload.public_id,
      ...(typeof payload.alt_text === "string"
        ? { alt_text: payload.alt_text }
        : {}),
    }
  );

  return getData(response);
};

export const listMedia = async (params = {}) => {
  const cleanParams = Object.fromEntries(
    Object.entries(params).filter(
      ([, value]) =>
        value !== "" &&
        value !== null &&
        value !== undefined
    )
  );

  const response = await dashboardApi.get(
    MEDIA_ENDPOINT,
    {
      params: cleanParams,
    }
  );

  return getListResults(getData(response), "media");
};

export const deleteMedia = async (id) => {
  if (id === undefined || id === null || id === "") {
    throw new Error("Media ID is required.");
  }

  await dashboardApi.delete(
    `${MEDIA_ENDPOINT}${encodeURIComponent(id)}/`
  );

  return id;
};

export const mediaApi = {
  getCloudinarySignature,
  createMediaRecord,
  listMedia,
  deleteMedia,
};

export default mediaApi;
