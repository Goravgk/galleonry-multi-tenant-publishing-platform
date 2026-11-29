import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { useAuth } from "./AuthContext";
import { publicationsApi } from "../api/publications";
import { STORAGE_KEYS } from "../api/client";

const ActivePublicationContext = createContext(null);

export const PUBLICATION_ROLES = {
  OWNER: "Owner",
  EDITOR: "Editor",
  AUTHOR: "Author",
};

const ROLE_PERMISSIONS = {
  Owner: new Set([
    "publication:view",
    "publication:update",
    "publication:delete",
    "theme:update",
    "team:view",
    "team:manage",
    "post:create",
    "post:edit_own",
    "post:edit_any",
    "post:publish",
    "post:schedule",
    "post:delete_own",
    "post:delete_any",
    "taxonomy:manage",
    "media:upload",
  ]),

  Editor: new Set([
    "publication:view",
    "team:view",
    "post:create",
    "post:edit_own",
    "post:edit_any",
    "post:publish",
    "post:schedule",
    "post:delete_own",
    "post:delete_any",
    "taxonomy:manage",
    "media:upload",
  ]),

  Author: new Set([
    "publication:view",
    "post:create",
    "post:edit_own",
    "post:delete_own",
    "media:upload",
  ]),
};

function getPublicationRole(publication) {
  const rawRole =
    publication?.role ??
    publication?.membership_role ??
    publication?.current_user_role ??
    publication?.membership?.role ??
    null;

  if (!rawRole) return null;

  const normalized = String(rawRole).toLowerCase();

  const roleMap = {
    owner: PUBLICATION_ROLES.OWNER,
    editor: PUBLICATION_ROLES.EDITOR,
    author: PUBLICATION_ROLES.AUTHOR,
  };

  return roleMap[normalized] || null;
}

function isPostAuthor(user, post) {
  if (!user || !post) return false;

  const authorId =
    post.author_id ??
    post.author?.id ??
    post.created_by_id ??
    post.created_by?.id;

  return (
    authorId != null &&
    String(authorId) === String(user.id)
  );
}

function isDraft(post) {
  return (
    String(post?.status || "").toLowerCase() === "draft"
  );
}

function checkPermission(role, user, action, resource = null) {
  if (!role || !action) return false;

  const permissions = ROLE_PERMISSIONS[role];

  if (!permissions) return false;

  if (role === PUBLICATION_ROLES.OWNER) {
    return permissions.has(action);
  }

  if (role === PUBLICATION_ROLES.EDITOR) {
    return permissions.has(action);
  }

  if (role === PUBLICATION_ROLES.AUTHOR) {
    if (
      action === "post:edit_own" ||
      action === "post:delete_own"
    ) {
      return (
        permissions.has(action) &&
        isPostAuthor(user, resource) &&
        (
          action !== "post:edit_own" ||
          isDraft(resource)
        )
      );
    }

    return permissions.has(action);
  }

  return false;
}

export function ActivePublicationProvider({ children }) {
  const queryClient = useQueryClient();

  const auth = useAuth();

  const user = auth.user;
  const isAuthenticated = auth.isAuthenticated;

  const isAuthLoading =
    auth.isLoading ?? auth.loading ?? false;

  const [activePublicationSlug, setActivePublicationSlugState] =
    useState(() =>
      localStorage.getItem(
        STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG
      )
    );

  const publicationQueryKey = useMemo(
    () => [
      "publications",
      user?.id ?? user?.email ?? null,
    ],
    [user?.id, user?.email]
  );

  const {
    data: publications = [],
    isLoading: isPublicationsLoading,
    isFetching: isPublicationsFetching,
    isError,
    error: publicationsError,
    refetch: refetchPublications,
  } = useQuery({
    queryKey: publicationQueryKey,
    queryFn: publicationsApi.list,
    enabled: Boolean(isAuthenticated && !isAuthLoading),
    staleTime: 60 * 1000,
    retry: 1,
  });

  const activePublication = useMemo(() => {
    return (
      publications.find(
        (publication) =>
          publication.slug === activePublicationSlug
      ) || null
    );
  }, [publications, activePublicationSlug]);

  const role = useMemo(
    () => getPublicationRole(activePublication),
    [activePublication]
  );

  const setActivePublication = useCallback(
    (publicationOrSlug) => {
      const slug =
        typeof publicationOrSlug === "string"
          ? publicationOrSlug
          : publicationOrSlug?.slug;

      if (!slug) {
        throw new Error("Publication slug is required.");
      }

      const target = publications.find(
        (publication) => publication.slug === slug
      );

      if (!target) {
        throw new Error(
          "You do not have access to this publication."
        );
      }

      if (slug === activePublicationSlug) {
        return;
      }

      localStorage.setItem(
        STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG,
        slug
      );

      setActivePublicationSlugState(slug);

      queryClient.invalidateQueries({
        predicate: (query) =>
          query.queryKey[0] !== "publications",
      });
    },
    [
      publications,
      activePublicationSlug,
      queryClient,
    ]
  );

  const switchPublication = useCallback(
    (slug) => {
      setActivePublication(slug);
    },
    [setActivePublication]
  );

  useEffect(() => {
    if (!isAuthenticated || isAuthLoading) return;

    if (isPublicationsLoading) return;

    if (publications.length === 0) {
      localStorage.removeItem(
        STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG
      );

      setActivePublicationSlugState(null);
      return;
    }

    const storedPublicationExists = publications.some(
      (publication) =>
        publication.slug === activePublicationSlug
    );

    if (!storedPublicationExists) {
      const firstPublication = publications[0];

      localStorage.setItem(
        STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG,
        firstPublication.slug
      );

      setActivePublicationSlugState(
        firstPublication.slug
      );
    }
  }, [
    publications,
    activePublicationSlug,
    isAuthenticated,
    isAuthLoading,
    isPublicationsLoading,
  ]);

  useEffect(() => {
    if (isAuthLoading || isAuthenticated) return;

    localStorage.removeItem(
      STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG
    );

    setActivePublicationSlugState(null);
  }, [isAuthenticated, isAuthLoading]);

  const createPublicationMutation = useMutation({
    mutationFn: publicationsApi.create,

    onSuccess: async (newPublication) => {
      if (!newPublication?.slug) {
        await queryClient.invalidateQueries({
          queryKey: publicationQueryKey,
        });

        return;
      }

      queryClient.setQueryData(
        publicationQueryKey,
        (oldPublications = []) => {
          const exists = oldPublications.some(
            (publication) =>
              publication.slug === newPublication.slug
          );

          return exists
            ? oldPublications
            : [...oldPublications, newPublication];
        }
      );

      localStorage.setItem(
        STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG,
        newPublication.slug
      );

      setActivePublicationSlugState(
        newPublication.slug
      );

      await queryClient.invalidateQueries({
        queryKey: publicationQueryKey,
      });
    },
  });

  const createPublication = useCallback(
    async (payload) => {
      return createPublicationMutation.mutateAsync(payload);
    },
    [createPublicationMutation.mutateAsync]
  );

  const can = useCallback(
    (action, resource = null) => {
      return checkPermission(
        role,
        user,
        action,
        resource
      );
    },
    [role, user]
  );

  const refreshPublications = useCallback(
    async () => {
      const result = await refetchPublications();

      return result.data || [];
    },
    [refetchPublications]
  );

  const value = useMemo(
    () => ({
      publications,
      activePublication,
      activePublicationSlug,
      activeSlug: activePublicationSlug,

      role,
      can,

      setActivePublication,
      switchPublication,

      createPublication,
      isCreatingPublication:
        createPublicationMutation.isPending,

      isLoading:
        isAuthLoading || isPublicationsLoading,
      isFetching: isPublicationsFetching,
      isError,
      error: publicationsError,
      createError: createPublicationMutation.error,

      refreshPublications,
      refetchPublications,
    }),
    [
      publications,
      activePublication,
      activePublicationSlug,
      role,
      can,
      setActivePublication,
      switchPublication,
      createPublication,
      createPublicationMutation.isPending,
      createPublicationMutation.error,
      isAuthLoading,
      isPublicationsLoading,
      isPublicationsFetching,
      isError,
      publicationsError,
      refreshPublications,
      refetchPublications,
    ]
  );

  return (
    <ActivePublicationContext.Provider value={value}>
      {children}
    </ActivePublicationContext.Provider>
  );
}

export function useActivePublication() {
  const context = useContext(ActivePublicationContext);

  if (!context) {
    throw new Error(
      "useActivePublication must be used within an ActivePublicationProvider."
    );
  }

  return context;
}

export default ActivePublicationContext;
