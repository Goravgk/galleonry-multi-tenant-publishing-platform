
import {
  dashboardApi,
  STORAGE_KEYS,
  resetRedirectState,
} from "./client";


async function login(credentials) {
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

function logout() {
  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);

  localStorage.removeItem(
    STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG
  );

  resetRedirectState();

  window.dispatchEvent(new Event("auth:logout"));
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
  logout,
  getAccessToken,
  getRefreshToken,
  hasStoredTokens,
};

export default authApi;
