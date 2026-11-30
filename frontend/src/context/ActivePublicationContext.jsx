import {
  useCallback,
  useEffect,
  useMemo,
  useState,
} from "react";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import { useAuth } from "./AuthContextValue";
import { publicationsApi } from "../api/publications";
import { STORAGE_KEYS } from "../api/client";
import { getPublicationsErrorMessage } from "../utils/publicationError";
import { ActivePublicationContext } from "./ActivePublicationContextValue";

const PUBLICATION_ROLES = {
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
    "team:invite",
    "team:update_role",
    "team:remove",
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

  if (action === "post:edit") {
    return (
      checkPermission(role, user, "post:edit_any", resource) ||
      checkPermission(role, user, "post:edit_own", resource)
    );
  }

  if (action === "post:delete") {
    return (
      checkPermission(role, user, "post:delete_any", resource) ||
      checkPermission(role, user, "post:delete_own", resource)
    );
  }

  if (
    action === "category:create" ||
    action === "tag:create"
  ) {
    return checkPermission(
      role,
      user,
      "taxonomy:manage",
      resource
    );
  }

  if (action === "post:archive") {
    return checkPermission(
      role,
      user,
      "post:edit_any",
      resource
    );
  }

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
        isDraft(resource)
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

  const [storedActivePublicationSlug, setActivePublicationSlugState] =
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
  const publicationsErrorForDisplay = useMemo(
    () =>
      publicationsError
        ? {
            message: getPublicationsErrorMessage(publicationsError),
          }
        : null,
    [publicationsError]
  );

  const activePublicationSlug = useMemo(() => {
    if (!isAuthenticated || isAuthLoading) return null;

    const storedPublicationExists = publications.some(
      (publication) =>
        publication.slug === storedActivePublicationSlug
    );

    if (storedPublicationExists || isPublicationsLoading) {
      return storedActivePublicationSlug;
    }

    return publications[0]?.slug ?? null;
  }, [
    isAuthenticated,
    isAuthLoading,
    isPublicationsLoading,
    publications,
    storedActivePublicationSlug,
  ]);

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
    if (isAuthLoading) return;

    if (!isAuthenticated || !activePublicationSlug) {
      localStorage.removeItem(
        STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG
      );
      return;
    }

    localStorage.setItem(
      STORAGE_KEYS.ACTIVE_PUBLICATION_SLUG,
      activePublicationSlug
    );
  }, [
    activePublicationSlug,
    isAuthenticated,
    isAuthLoading,
  ]);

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

  const { mutateAsync: mutateCreatePublication } =
    createPublicationMutation;

  const createPublication = useCallback(
    (payload) => mutateCreatePublication(payload),
    [mutateCreatePublication]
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
      error: publicationsErrorForDisplay,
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
      publicationsErrorForDisplay,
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
