
import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { useQueryClient } from "@tanstack/react-query";

import authApi from "../api/auth";
import { STORAGE_KEYS } from "../api/client";
import { AuthContext } from "./AuthContextValue";

function isAccessTokenValid(token) {
  if (typeof token !== "string") return false;

  try {
    const encodedPayload = token.split(".")[1];
    if (!encodedPayload) return false;

    const base64 = encodedPayload
      .replace(/-/g, "+")
      .replace(/_/g, "/")
      .padEnd(Math.ceil(encodedPayload.length / 4) * 4, "=");
    const binaryPayload = atob(base64);
    const payloadBytes = Uint8Array.from(
      binaryPayload,
      (character) => character.charCodeAt(0)
    );
    const payload = JSON.parse(
      new TextDecoder().decode(payloadBytes)
    );

    return (
      Number.isFinite(payload.exp) &&
      payload.exp * 1000 > Date.now()
    );
  } catch {
    return false;
  }
}

function readInitialAuthState() {
  const storedAccess = localStorage.getItem(
    STORAGE_KEYS.ACCESS_TOKEN
  );
  const storedRefresh = localStorage.getItem(
    STORAGE_KEYS.REFRESH_TOKEN
  );
  const hasAnyToken = Boolean(storedAccess || storedRefresh);
  const hasCompleteSession = Boolean(storedAccess && storedRefresh);
  const accessIsValid =
    hasCompleteSession && isAccessTokenValid(storedAccess);
  const cachedUser = hasCompleteSession
    ? authApi.getCachedUserProfile()
    : null;

  return {
    user: cachedUser,
    accessToken: accessIsValid ? storedAccess : null,
    refreshToken: hasCompleteSession ? storedRefresh : null,
    isLoading:
      hasAnyToken &&
      (!hasCompleteSession || !accessIsValid || !cachedUser),
  };
}

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();

  const authVersionRef = useRef(0);

  const [initialAuthState] = useState(readInitialAuthState);
  const [user, setUser] = useState(initialAuthState.user);
  const [accessToken, setAccessToken] = useState(
    initialAuthState.accessToken
  );
  const [refreshToken, setRefreshToken] = useState(
    initialAuthState.refreshToken
  );
  const [isLoading, setIsLoading] = useState(
    initialAuthState.isLoading
  );

  const syncTokens = useCallback(() => {
    setAccessToken(
      localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN)
    );

    setRefreshToken(
      localStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN)
    );
  }, []);

  const clearAuthState = useCallback(() => {
    authApi.clearCachedUserProfile();
    setUser(null);
    setAccessToken(null);
    setRefreshToken(null);
  }, []);

  const handleLogout = useCallback(() => {
    authVersionRef.current += 1;

    clearAuthState();
    setIsLoading(false);

    queryClient.clear();
  }, [clearAuthState, queryClient]);

  useEffect(() => {
    window.addEventListener("auth:logout", handleLogout);

    return () => {
      window.removeEventListener(
        "auth:logout",
        handleLogout
      );
    };
  }, [handleLogout]);

  const refreshProfileInBackground = useCallback(
    async (version) => {
      try {
        const currentUser = await authApi.getMe();

        if (version !== authVersionRef.current) return;

        authApi.cacheUserProfile(currentUser);
        setUser(currentUser);
        syncTokens();
      } catch (error) {
        if (version !== authVersionRef.current) return;

        if (
          error.response?.status === 401 ||
          !authApi.hasStoredTokens()
        ) {
          authApi.clearLocalSession();
          return;
        }

        console.error(
          "Could not refresh the cached user profile.",
          error
        );
      }
    },
    [syncTokens]
  );

  useEffect(() => {
    let cancelled = false;

    const version = authVersionRef.current;

    async function hydrateAuth() {
      const storedAccess = authApi.getAccessToken();
      const storedRefresh = authApi.getRefreshToken();
      const hasAnyToken = Boolean(storedAccess || storedRefresh);

      if (!storedAccess || !storedRefresh) {
        if (hasAnyToken) {
          authApi.clearLocalSession();
        } else {
          clearAuthState();
        }
        setIsLoading(false);
        return;
      }

      const cachedUser = authApi.getCachedUserProfile();
      const accessIsValid = isAccessTokenValid(storedAccess);

      if (accessIsValid && cachedUser) {
        setUser(cachedUser);
        syncTokens();
        setIsLoading(false);
        void refreshProfileInBackground(version);
        return;
      }

      try {
        if (!accessIsValid) {
          await authApi.refreshAccessToken();
        }

        if (
          cancelled ||
          version !== authVersionRef.current
        ) {
          return;
        }

        syncTokens();

        if (cachedUser) {
          setUser(cachedUser);
          setIsLoading(false);
          void refreshProfileInBackground(version);
          return;
        }

        const currentUser = await authApi.getMe();

        if (
          cancelled ||
          version !== authVersionRef.current
        ) {
          return;
        }

        authApi.cacheUserProfile(currentUser);
        setUser(currentUser);
      } catch (error) {
        if (
          cancelled ||
          version !== authVersionRef.current
        ) {
          return;
        }

        if (
          error.response?.status === 401 ||
          !authApi.hasStoredTokens()
        ) {
          authApi.clearLocalSession();
        } else if (cachedUser) {
          setUser(cachedUser);
          setIsLoading(false);
          console.error(
            "Could not restore the authenticated session.",
            error
          );
        } else {
          clearAuthState();
          setIsLoading(false);
          console.error(
            "Could not load the authenticated user.",
            error
          );
        }
      } finally {
        if (
          !cancelled &&
          version === authVersionRef.current
        ) {
          setIsLoading(false);
        }
      }
    }

    hydrateAuth();

    return () => {
      cancelled = true;
    };
  }, [clearAuthState, refreshProfileInBackground, syncTokens]);

  const login = useCallback(
    async (credentials) => {
      await queryClient.cancelQueries();
      queryClient.clear();

      const version = ++authVersionRef.current;

      try {
        await authApi.login(credentials);

        if (version !== authVersionRef.current) {
          throw new Error(
            "Authentication session was invalidated."
          );
        }

        syncTokens();

        const currentUser = await authApi.getMe();

        if (version !== authVersionRef.current) {
          throw new Error(
            "Authentication session was invalidated."
          );
        }

        authApi.cacheUserProfile(currentUser);
        setUser(currentUser);
        syncTokens();

        return currentUser;
      } catch (error) {
        if (version === authVersionRef.current) {
          if (authApi.hasStoredTokens()) {
            authApi.clearLocalSession();
          }

          clearAuthState();
        }

        throw error;
      }
    },
    [clearAuthState, syncTokens, queryClient]
  );

  const register = useCallback(async (payload) => {
    return authApi.register(payload);
  }, []);

  const logout = useCallback(async () => authApi.logout(), []);

  const refreshUser = useCallback(async () => {
    const version = authVersionRef.current;

    try {
      const currentUser = await authApi.getMe();

      if (version !== authVersionRef.current) {
        return null;
      }

      authApi.cacheUserProfile(currentUser);
      setUser(currentUser);
      syncTokens();

      return currentUser;
    } catch (error) {
      if (version !== authVersionRef.current) {
        return null;
      }

      throw error;
    }
  }, [syncTokens]);

  const isAuthenticated = Boolean(
    user && accessToken && refreshToken
  );

  const value = useMemo(
    () => ({
      user,
      accessToken,
      refreshToken,
      isAuthenticated,
      isLoading,
      login,
      register,
      logout,
      refreshUser,
    }),
    [
      user,
      accessToken,
      refreshToken,
      isAuthenticated,
      isLoading,
      login,
      register,
      logout,
      refreshUser,
    ]
  );

  return (
    <AuthContext.Provider value={value}>
      {children}
    </AuthContext.Provider>
  );
}
