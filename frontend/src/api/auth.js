
import {
  dashboardApi,
  STORAGE_KEYS,
  refreshStoredAccessToken,
  resetRedirectState,
} from "./client";


async function login(credentials) {
  resetRedirectState();
  clearCachedUserProfile();

  const { data } = await dashboardApi.post(
    "/auth/login/",
    credentials
  );

  if (!data?.access || !data?.refresh) {
    throw new Error("Invalid login response from server.");
  }

  localStorage.setItem(
    STORAGE_KEYS.ACCESS_TOKEN,
    data.access
  );

  localStorage.setItem(
    STORAGE_KEYS.REFRESH_TOKEN,
    data.refresh
  );

  return data;
}

async function register(payload) {
  const { data } = await dashboardApi.post(
    "/auth/register/",
    payload
  );

  return data;
}

async function getMe() {
  const { data } = await dashboardApi.get("/auth/me/");

  return data;
}

function getCachedUserProfile() {
  const cachedProfile = localStorage.getItem(
    STORAGE_KEYS.USER_PROFILE
  );
  if (!cachedProfile) return null;

  try {
    const user = JSON.parse(cachedProfile);
    if (
      !user ||
      typeof user !== "object" ||
      user.id == null ||
      typeof user.email !== "string" ||
      typeof user.full_name !== "string"
    ) {
      clearCachedUserProfile();
      return null;
    }

    return {
      id: user.id,
      email: user.email,
      full_name: user.full_name,
    };
  } catch {
    clearCachedUserProfile();
    return null;
  }
}

function cacheUserProfile(user) {
  if (
    !user ||
    typeof user !== "object" ||
    user.id == null ||
    typeof user.email !== "string"
  ) {
    throw new Error("Invalid user profile received from server.");
  }

  localStorage.setItem(
    STORAGE_KEYS.USER_PROFILE,
    JSON.stringify({
      id: user.id,
      email: user.email,
      full_name:
        typeof user.full_name === "string"
          ? user.full_name
          : "",
    })
  );
}

function clearCachedUserProfile() {
  localStorage.removeItem(STORAGE_KEYS.USER_PROFILE);
}

function clearLocalSession() {
  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
  clearCachedUserProfile();
  localStorage.removeItem(
    STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG
  );
  resetRedirectState();
  window.dispatchEvent(new Event("auth:logout"));
}

async function logout() {
  const refresh = getRefreshToken();
  clearLocalSession();

  if (!refresh) {
    return;
  }

  try {
    await dashboardApi.post("/auth/logout/", { refresh });
  } catch (error) {
    if (error.response?.status !== 400) {
      throw error;
    }
  }
}

function getAccessToken() {
  return localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN);
}

function getRefreshToken() {
  return localStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN);
}

function hasStoredTokens() {
  return Boolean(
    getAccessToken() && getRefreshToken()
  );
}

export const authApi = {
  login,
  register,
  getMe,
  getCachedUserProfile,
  cacheUserProfile,
  clearCachedUserProfile,
  refreshAccessToken: refreshStoredAccessToken,
  logout,
  clearLocalSession,
  getAccessToken,
  getRefreshToken,
  hasStoredTokens,
};

export default authApi;
