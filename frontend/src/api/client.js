
import axios from "axios";

const API_BASE_URL = (
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8000/api"
).replace(/\/+$/, "");

const TOKEN_REFRESH_URL = `${API_BASE_URL}/auth/token/refresh/`;

export const STORAGE_KEYS = {
  ACCESS_TOKEN: "mtp_access_token",
  REFRESH_TOKEN: "mtp_refresh_token",
  USER_PROFILE: "mtp_user_profile",
  ACTIVE_PUBLICATION_SLUG: "mtp_active_publication_slug",
};

const DEFAULT_HEADERS = {
  "Content-Type": "application/json",
  Accept: "application/json",
};

const REQUEST_TIMEOUT = 30000;

export const publicApi = axios.create({
  baseURL: `${API_BASE_URL}/public`,
  headers: { ...DEFAULT_HEADERS },
  timeout: REQUEST_TIMEOUT,
});

export const dashboardApi = axios.create({
  baseURL: API_BASE_URL,
  headers: { ...DEFAULT_HEADERS },
  timeout: REQUEST_TIMEOUT,
});

let refreshPromise = null;
let isRedirecting = false;
let refreshGeneration = 0;

export function resetRedirectState() {
  isRedirecting = false;
  refreshGeneration += 1;
  refreshPromise = null;
}

function handleAuthenticationFailure() {
  refreshGeneration += 1;
  refreshPromise = null;

  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.USER_PROFILE);
  localStorage.removeItem(STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG);

  window.dispatchEvent(new Event("auth:logout"));

  if (!isRedirecting) {
    isRedirecting = true;

    if (
      !["/login", "/register"].includes(window.location.pathname)
    ) {
      window.location.replace("/login");
    }
  }
}

async function refreshAccessToken() {
  if (refreshPromise) {
    return refreshPromise;
  }

  const generation = refreshGeneration;
  const refreshToken = localStorage.getItem(
    STORAGE_KEYS.REFRESH_TOKEN
  );

  if (!refreshToken) {
    handleAuthenticationFailure();
    throw new Error("Refresh token not found.");
  }

  const pendingRefresh = axios
    .post(
      TOKEN_REFRESH_URL,
      {
        refresh: refreshToken,
      },
      {
        headers: { ...DEFAULT_HEADERS },
        timeout: REQUEST_TIMEOUT,
      }
    )
    .then(({ data }) => {
      if (generation !== refreshGeneration) {
        throw new Error("Authentication session changed.");
      }

      if (!data?.access) {
        throw new Error("Invalid token refresh response.");
      }

      localStorage.setItem(
        STORAGE_KEYS.ACCESS_TOKEN,
        data.access
      );

      if (data.refresh) {
        localStorage.setItem(
          STORAGE_KEYS.REFRESH_TOKEN,
          data.refresh
        );
      }

      isRedirecting = false;

      return data.access;
    })
    .catch((error) => {
      const status = error?.response?.status;
      const refreshRejected =
        status === 400 ||
        status === 401 ||
        status === 403 ||
        error?.message === "Invalid token refresh response.";

      if (generation === refreshGeneration && refreshRejected) {
        handleAuthenticationFailure();
      }

      throw error;
    });

  refreshPromise = pendingRefresh;

  try {
    return await pendingRefresh;
  } finally {
    if (refreshPromise === pendingRefresh) {
      refreshPromise = null;
    }
  }
}

export function refreshStoredAccessToken() {
  return refreshAccessToken();
}

dashboardApi.interceptors.request.use(
  (config) => {
    const accessToken = localStorage.getItem(
      STORAGE_KEYS.ACCESS_TOKEN
    );

    const activePublicationSlug = localStorage.getItem(
      STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG
    );

    if (accessToken) {
      config.headers.set(
        "Authorization",
        `Bearer ${accessToken}`
      );
    }

    if (
      activePublicationSlug &&
      !config.headers.has("X-Publication-Slug")
    ) {
      config.headers.set(
        "X-Publication-Slug",
        activePublicationSlug
      );
    }

    return config;
  },
  (error) => Promise.reject(error)
);

dashboardApi.interceptors.response.use(
  (response) => response,

  async (error) => {
    const originalRequest = error.config;

    if (
      !error.response ||
      error.response.status !== 401 ||
      !originalRequest
    ) {
      return Promise.reject(error);
    }

    const requestUrl = originalRequest.url || "";

    const isAuthEndpoint =
      requestUrl.includes("/auth/login/") ||
      requestUrl.includes("/auth/register/") ||
      requestUrl.includes("/auth/logout/") ||
      requestUrl.includes("/auth/token/refresh/");

    if (isAuthEndpoint || originalRequest._retry) {
      return Promise.reject(error);
    }

    originalRequest._retry = true;

    try {
      const newAccessToken = await refreshAccessToken();

      originalRequest.headers.set(
        "Authorization",
        `Bearer ${newAccessToken}`
      );

      return dashboardApi(originalRequest);
    } catch (refreshError) {
      return Promise.reject(refreshError);
    }
  }
);

publicApi.interceptors.response.use(
  (response) => response,
  (error) => Promise.reject(error)
);

export default dashboardApi;
