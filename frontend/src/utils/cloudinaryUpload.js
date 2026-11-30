
import {
  getCloudinarySignature,
  createMediaRecord,
} from "../api/media";

const MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024; 
const UPLOAD_TIMEOUT_MS = 60 * 1000;

const ALLOWED_IMAGE_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
  "image/gif",
  "image/avif",
]);

export const validateImageFile = (file) => {
  if (
    !file ||
    typeof File === "undefined" ||
    !(file instanceof File)
  ) {
    throw new Error("Please select a valid image file.");
  }

  if (file.size === 0) {
    throw new Error("The selected image is empty.");
  }

  if (!ALLOWED_IMAGE_TYPES.has(file.type)) {
    throw new Error(
      "Unsupported format. Use JPEG, PNG, WebP, GIF, or AVIF."
    );
  }

  if (file.size > MAX_FILE_SIZE_BYTES) {
    throw new Error("Image size must not exceed 5 MB.");
  }
};

const validateCloudinaryConfig = (config) => {
  if (
    !config ||
    typeof config.cloud_name !== "string" ||
    !/^[a-zA-Z0-9_-]+$/.test(config.cloud_name)
  ) {
    throw new Error("Invalid Cloudinary cloud name.");
  }

  if (
    typeof config.api_key !== "string" ||
    !config.api_key.trim()
  ) {
    throw new Error("Invalid Cloudinary API key.");
  }

  if (
    !Number.isSafeInteger(Number(config.timestamp)) ||
    Number(config.timestamp) <= 0
  ) {
    throw new Error("Invalid Cloudinary timestamp.");
  }

  if (
    typeof config.signature !== "string" ||
    !config.signature.trim()
  ) {
    throw new Error("Invalid Cloudinary signature.");
  }

  if (
    config.folder !== undefined &&
    typeof config.folder !== "string"
  ) {
    throw new Error("Invalid Cloudinary upload folder.");
  }

  if (
    config.public_id !== undefined &&
    typeof config.public_id !== "string"
  ) {
    throw new Error("Invalid Cloudinary public ID.");
  }

  if (typeof config.overwrite !== "boolean") {
    throw new Error("Invalid Cloudinary overwrite setting.");
  }
};

const validateCloudinaryResponse = (uploaded) => {
  if (
    !uploaded ||
    typeof uploaded.secure_url !== "string" ||
    typeof uploaded.public_id !== "string" ||
    !Number.isFinite(uploaded.width) ||
    !Number.isFinite(uploaded.height)
  ) {
    throw new Error(
      "Cloudinary returned an invalid upload response."
    );
  }

  let secureUrl;

  try {
    secureUrl = new URL(uploaded.secure_url);
  } catch {
    throw new Error("Invalid Cloudinary image URL.");
  }

  if (
    secureUrl.protocol !== "https:" ||
    secureUrl.hostname !== "res.cloudinary.com" ||
    secureUrl.username ||
    secureUrl.password
  ) {
    throw new Error("Unexpected Cloudinary image URL.");
  }

  return secureUrl;
};


export const uploadImageToCloudinary = async (
  file,
  { persistRecord = true } = {}
) => {
  validateImageFile(file);

  const signatureData = await getCloudinarySignature();

  validateCloudinaryConfig(signatureData);

  const {
    cloud_name,
    api_key,
    timestamp,
    signature,
    folder,
    public_id,
    overwrite,
  } = signatureData;

  const formData = new FormData();

  formData.append("file", file);
  formData.append("api_key", api_key);
  formData.append("timestamp", String(timestamp));
  formData.append("signature", signature);

  if (folder) {
    formData.append("folder", folder);
  }

  if (public_id) {
    formData.append("public_id", public_id);
  }

  formData.append("overwrite", String(overwrite));

  const uploadUrl = `https://api.cloudinary.com/v1_1/${encodeURIComponent(
    cloud_name
  )}/image/upload`;

  const controller = new AbortController();
  const timeoutId = setTimeout(
    () => controller.abort(),
    UPLOAD_TIMEOUT_MS
  );
  let response;

  try {
    response = await fetch(uploadUrl, {
      method: "POST",
      body: formData,
      signal: controller.signal,
    });
  } catch (error) {
    if (error?.name === "AbortError") {
      throw new Error(
        "Image upload timed out. Please try again.",
        { cause: error }
      );
    }

    throw error;
  } finally {
    clearTimeout(timeoutId);
  }

  const uploaded = await response.json().catch(() => null);

  if (!response.ok) {
    throw new Error(
      uploaded?.error?.message ||
        "Cloudinary image upload failed."
    );
  }

  validateCloudinaryResponse(uploaded);

  const result = {
    secure_url: uploaded.secure_url,
    public_id: uploaded.public_id,
    width: uploaded.width,
    height: uploaded.height,
  };

  if (persistRecord) {
    try {
      await createMediaRecord({
        public_id: result.public_id,
      });
    } catch (error) {
      const registrationError = new Error(
        "Image uploaded successfully, but saving its media record failed.",
        { cause: error }
      );

      registrationError.uploadedAsset = result;

      throw registrationError;
    }
  }

  return result;
};

export default uploadImageToCloudinary;
