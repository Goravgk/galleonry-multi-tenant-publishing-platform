
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { useQueryClient } from "@tanstack/react-query";

import authApi from "../api/auth";
import { STORAGE_KEYS } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const queryClient = useQueryClient();

  const authVersionRef = useRef(0);

  const [user, setUser] = useState(null);

  const [accessToken, setAccessToken] = useState(() =>
    localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN)
  );

  const [refreshToken, setRefreshToken] = useState(() =>
    localStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN)
  );

  const [isLoading, setIsLoading] = useState(true);

  const syncTokens = useCallback(() => {
    setAccessToken(
      localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN)
    );

    setRefreshToken(
      localStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN)
    );
  }, []);

  const clearAuthState = useCallback(() => {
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

  useEffect(() => {
    let cancelled = false;

    const version = authVersionRef.current;

    async function hydrateAuth() {
      const storedAccess = localStorage.getItem(
        STORAGE_KEYS.ACCESS_TOKEN
      );

      const storedRefresh = localStorage.getItem(
        STORAGE_KEYS.REFRESH_TOKEN
      );

      if (!storedAccess || !storedRefresh) {
        if (!cancelled) {
          clearAuthState();
          setIsLoading(false);
        }

        return;
      }

      try {
        const currentUser = await authApi.getMe();

        if (
          cancelled ||
          version !== authVersionRef.current
        ) {
          return;
        }

        setUser(currentUser);
        syncTokens();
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
          authApi.logout();
        } else {
          clearAuthState();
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
  }, [clearAuthState, syncTokens]);

  const login = useCallback(
    async (credentials) => {
      await queryClient.cancelQueries();
      queryClient.clear();

      const version = authVersionRef.current;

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

        setUser(currentUser);
        syncTokens();

        return currentUser;
      } catch (error) {
        if (version === authVersionRef.current) {
          if (authApi.hasStoredTokens()) {
            authApi.logout();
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

  const logout = useCallback(() => {
    authApi.logout();
  }, []);

  const refreshUser = useCallback(async () => {
    const version = authVersionRef.current;

    try {
      const currentUser = await authApi.getMe();

      if (version !== authVersionRef.current) {
        return null;
      }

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

export function useAuth() {
  const context = useContext(AuthContext);

  if (!context) {
    throw new Error(
      "useAuth must be used within an AuthProvider."
    );
  }

  return context;
}

export default AuthContext;
