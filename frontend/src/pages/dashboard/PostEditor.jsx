import {
  useCallback,
  useEffect,
  useRef,
  useState,
} from "react";
import { Link, useNavigate, useParams } from "react-router";

import {
  useQuery,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";

import {
  ArrowLeft,
  Save,
  Send,
  CalendarClock,
  ImagePlus,
  Trash2,
  Plus,
  LoaderCircle,
  Check,
  AlertCircle,
  X,
} from "lucide-react";

import { useActivePublication } from "../../context/ActivePublicationContextValue";
import { useAuth } from "../../context/AuthContextValue";
import TiptapEditor from "../../components/TiptapEditor";
import { uploadImageToCloudinary } from "../../utils/cloudinaryUpload";
import { getPostStatus } from "../../utils/postStatus";

import {
  getPost,
  createPost,
  updatePost,
  publishPost,
  schedulePost,
  listCategories,
  createCategory,
  listTags,
  createTag,
} from "../../api/posts";

const slugify = (text) =>
  String(text || "")
    .toLowerCase()
    .trim()
    .replace(/['’]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 120);

const toLocalDatetimeInput = (isoString) => {
  if (!isoString) return "";

  const date = new Date(isoString);

  if (Number.isNaN(date.getTime())) return "";

  const offset = date.getTimezoneOffset() * 60000;

  return new Date(date.getTime() - offset)
    .toISOString()
    .slice(0, 16);
};

const formatErrorValue = (value) => {
  if (Array.isArray(value)) {
    return value.map(formatErrorValue).join(", ");
  }

  if (value && typeof value === "object") {
    return Object.entries(value)
      .map(([field, nestedValue]) =>
        `${field}: ${formatErrorValue(nestedValue)}`
      )
      .join(" | ");
  }

  return String(value);
};

const normalizeError = (error) => {
  const data = error?.response?.data;

  if (typeof data?.detail === "string") return data.detail;
  if (typeof data?.error === "string") return data.error;

  if (data?.detail != null) {
    return formatErrorValue(data.detail);
  }

  if (data?.error != null) {
    return formatErrorValue(data.error);
  }

  if (data && typeof data === "object") {
    return formatErrorValue(data);
  }

  if (
    error?.code === "ECONNABORTED" ||
    error?.message?.toLowerCase().includes("timeout") ||
    error?.message?.toLowerCase().includes("network")
  ) {
    return "We couldn't complete your request right now. Please try again.";
  }

  return "Something went wrong. Please try again.";
};

const formatSavedTime = (date) => {
  if (!date || Number.isNaN(date.getTime())) return "";

  return new Intl.DateTimeFormat(undefined, {
    hour: "numeric",
    minute: "2-digit",
  }).format(date);
};

const getServerDraftSnapshot = (post) => {
  const category =
    typeof post?.category === "object"
      ? post.category?.id
      : post?.category;

  return {
    title: post?.title || "",
    slug: post?.slug || "",
    excerpt: post?.excerpt || "",
    coverImageUrl:
      post?.cover_image_url ||
      post?.cover_image ||
      "",
    categoryId: category == null ? "" : String(category),
    selectedTagIds: Array.isArray(post?.tags)
      ? post.tags.map((tag) =>
          String(typeof tag === "object" ? tag.id : tag)
        )
      : [],
    contentJson:
      post?.content_json ||
      post?.content ||
      null,
    contentHtml: post?.content_html || "",
  };
};

const isValidEditorContent = (content) =>
  content == null ||
  typeof content === "string" ||
  (typeof content === "object" &&
    !Array.isArray(content) &&
    content.type === "doc" &&
    Array.isArray(content.content));

const restoreLocalDraft = (storageKey, serverSnapshot) => {
  if (!storageKey) {
    return { snapshot: serverSnapshot, restored: false };
  }

  try {
    const storedDraft = localStorage.getItem(storageKey);
    if (!storedDraft) {
      return { snapshot: serverSnapshot, restored: false };
    }

    const draft = JSON.parse(storedDraft);
    if (!draft || typeof draft !== "object" || Array.isArray(draft)) {
      throw new Error("Stored draft backup has an invalid shape.");
    }

    return {
      snapshot: {
        title:
          typeof draft.title === "string"
            ? draft.title
            : serverSnapshot.title,
        slug:
          typeof draft.slug === "string"
            ? draft.slug
            : serverSnapshot.slug,
        excerpt:
          typeof draft.excerpt === "string"
            ? draft.excerpt
            : serverSnapshot.excerpt,
        coverImageUrl:
          typeof draft.coverImageUrl === "string"
            ? draft.coverImageUrl
            : serverSnapshot.coverImageUrl,
        categoryId:
          !Object.prototype.hasOwnProperty.call(draft, "categoryId") ||
          (draft.categoryId != null &&
            typeof draft.categoryId !== "string" &&
            typeof draft.categoryId !== "number")
            ? serverSnapshot.categoryId
            : draft.categoryId == null
              ? ""
              : String(draft.categoryId),
        selectedTagIds:
          Array.isArray(draft.selectedTagIds) &&
          draft.selectedTagIds.every(
            (id) => typeof id === "string" || typeof id === "number"
          )
          ? draft.selectedTagIds.map(String)
          : serverSnapshot.selectedTagIds,
        contentJson:
          Object.prototype.hasOwnProperty.call(draft, "contentJson") &&
          isValidEditorContent(draft.contentJson)
            ? draft.contentJson
            : serverSnapshot.contentJson,
        contentHtml:
          typeof draft.contentHtml === "string"
            ? draft.contentHtml
            : serverSnapshot.contentHtml,
      },
      restored: true,
    };
  } catch (error) {
    console.error("Could not restore the local post draft.", error);
    try {
      localStorage.removeItem(storageKey);
    } catch (removeError) {
      console.error("Could not remove the invalid local post draft.", removeError);
    }
    return { snapshot: serverSnapshot, restored: false };
  }
};

const removeLocalDraft = (storageKey) => {
  if (!storageKey) return true;

  try {
    localStorage.removeItem(storageKey);
    return true;
  } catch (error) {
    console.error("Could not remove the local post draft.", error);
    return false;
  }
};

export default function PostEditor() {
  const { postId } = useParams();
  const isEditMode = Boolean(postId);
  const { activePublication } = useActivePublication();
  const publicationSlug = activePublication?.slug;

  const {
    data: existingPost,
    isLoading: isLoadingPost,
    isError: isPostError,
    refetch,
  } = useQuery({
    queryKey: ["post", publicationSlug, postId],
    queryFn: () => getPost(postId),
    enabled: Boolean(publicationSlug && isEditMode),
  });

  if (isEditMode && isLoadingPost) {
    return (
      <div
        className="flex min-h-screen items-center justify-center bg-white text-sm text-neutral-500"
        role="status"
      >
        Loading post...
      </div>
    );
  }

  if (isEditMode && isPostError) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white p-4">
        <div className="w-full max-w-3xl rounded-lg border border-neutral-200 bg-white p-6">
          <div className="flex items-center gap-2 text-neutral-900">
            <AlertCircle size={19} />
            <h2 className="font-display text-xl font-normal">
              We couldn't load this post.
            </h2>
          </div>
          <p className="mt-2 text-sm text-neutral-500">
            Something went wrong while fetching your post. Please try again.
          </p>
          <div className="mt-5 flex items-center gap-3">
            <button
              type="button"
              onClick={() => refetch()}
              className="rounded border border-neutral-200 bg-white px-4 py-2 text-sm font-medium text-neutral-900 transition hover:bg-neutral-50"
            >
              Try Again
            </button>
            <Link
              to="/dashboard/posts"
              className="text-sm font-medium text-neutral-600 hover:text-neutral-900 hover:underline"
            >
              Back to Posts
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <PostEditorForm
      key={`${publicationSlug || ""}:${postId || "new"}`}
      postId={postId}
      existingPost={existingPost}
    />
  );
}

function PostEditorForm({ postId, existingPost }) {
  const isEditMode = Boolean(postId);

  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const { activePublication, can, role } = useActivePublication();
  const { user } = useAuth();

  const publicationSlug = activePublication?.slug;
  const draftStorageKey = publicationSlug
    ? `draft:${publicationSlug}:${postId || "new"}`
    : null;
  const serverDraftSnapshot = getServerDraftSnapshot(existingPost);
  const [initialDraft] = useState(() =>
    restoreLocalDraft(draftStorageKey, serverDraftSnapshot)
  );
  const initialSnapshot = initialDraft.snapshot;

  const coverInputRef = useRef(null);

  const [title, setTitle] = useState(initialSnapshot.title);
  const [slug, setSlug] = useState(initialSnapshot.slug);

  const [slugManuallyEdited, setSlugManuallyEdited] =
    useState(Boolean(postId || initialDraft.restored));

  const [excerpt, setExcerpt] = useState(
    initialSnapshot.excerpt
  );
  const [coverImageUrl, setCoverImageUrl] = useState(
    initialSnapshot.coverImageUrl
  );

  const [categoryId, setCategoryId] = useState(
    initialSnapshot.categoryId
  );
  const [selectedTagIds, setSelectedTagIds] = useState(
    initialSnapshot.selectedTagIds
  );

  const [contentJson, setContentJson] = useState(
    initialSnapshot.contentJson
  );
  const [contentHtml, setContentHtml] = useState(
    initialSnapshot.contentHtml
  );
  const [initialEditorContent, setInitialEditorContent] = useState(
    () =>
      initialSnapshot.contentJson ||
      initialSnapshot.contentHtml ||
      null
  );

  const [scheduledFor, setScheduledFor] = useState(() =>
    existingPost?.published_at
      ? toLocalDatetimeInput(existingPost.published_at)
      : ""
  );

  const [showSchedulePicker, setShowSchedulePicker] =
    useState(() => getPostStatus(existingPost) === "scheduled");

  const [newCategoryName, setNewCategoryName] = useState("");
  const [newTagName, setNewTagName] = useState("");
  const [showNewCategory, setShowNewCategory] = useState(false);

  const [isUploadingCover, setIsUploadingCover] = useState(false);

  const [formError, setFormError] = useState("");
  const [statusMessage, setStatusMessage] = useState("");
  const [hasUnsavedChanges, setHasUnsavedChanges] = useState(
    initialDraft.restored
  );
  const [isLocalDraftRestored, setIsLocalDraftRestored] =
    useState(initialDraft.restored);
  const [wordCount, setWordCount] = useState(0);
  const [lastSavedAt, setLastSavedAt] = useState(() => {
    if (!existingPost?.updated_at) return null;

    const updatedAt = new Date(existingPost.updated_at);
    return Number.isNaN(updatedAt.getTime()) ? null : updatedAt;
  });
  const [isMetadataOpen, setIsMetadataOpen] = useState(false);
  const [editorContentRevision, setEditorContentRevision] = useState(0);
  const markUnsavedChanges = useCallback(() => {
    setHasUnsavedChanges(true);
  }, []);
  const handleEditorStatsChange = useCallback(({ words }) => {
    setWordCount(words);
  }, []);

  useEffect(() => {
    if (!hasUnsavedChanges || !draftStorageKey) return;

    try {
      localStorage.setItem(
        draftStorageKey,
        JSON.stringify({
          title,
          slug,
          excerpt,
          coverImageUrl,
          categoryId,
          selectedTagIds,
          contentJson,
          contentHtml,
        })
      );
    } catch (error) {
      console.error("Could not save the local post draft backup.", error);
    }
  }, [
    hasUnsavedChanges,
    draftStorageKey,
    title,
    slug,
    excerpt,
    coverImageUrl,
    categoryId,
    selectedTagIds,
    contentJson,
    contentHtml,
  ]);

  useEffect(() => {
    if (!statusMessage) return undefined;

    const timeoutId = setTimeout(() => {
      setStatusMessage("");
    }, 3000);

    return () => clearTimeout(timeoutId);
  }, [statusMessage]);

  useEffect(() => {
    if (!hasUnsavedChanges) return undefined;

    const handleBeforeUnload = (event) => {
      event.preventDefault();
      event.returnValue = "";
    };

    window.addEventListener("beforeunload", handleBeforeUnload);
    return () =>
      window.removeEventListener("beforeunload", handleBeforeUnload);
  }, [hasUnsavedChanges]);

  const canCreate =
    typeof can === "function" &&
    can("post:create");

  const canPublish =
    typeof can === "function" &&
    can("post:publish");

  const canCreateCategory =
    typeof can === "function" &&
    can("category:create");

  const canCreateTag =
    typeof can === "function" &&
    can("tag:create");

  const {
    data: categories = [],
    isLoading: categoriesLoading,
  } = useQuery({
    queryKey: ["categories", publicationSlug],
    queryFn: listCategories,
    enabled: Boolean(publicationSlug),
  });

  const {
    data: tags = [],
    isLoading: tagsLoading,
  } = useQuery({
    queryKey: ["tags", publicationSlug],
    queryFn: listTags,
    enabled: Boolean(publicationSlug),
  });

  const canEditThisPost = isEditMode
    ? Boolean(
        existingPost &&
        typeof can === "function" &&
        can("post:edit", existingPost)
      )
    : canCreate;

  const canManageCategories = canCreateCategory;
  const canManageTags = canCreateTag;

  const clearBackupAfterSuccess = useCallback(() => {
    if (!removeLocalDraft(draftStorageKey)) return;

    setHasUnsavedChanges(false);
    setIsLocalDraftRestored(false);
  }, [draftStorageKey]);

  const applyDraftSnapshot = useCallback((snapshot) => {
    setTitle(snapshot.title);
    setSlug(snapshot.slug);
    setExcerpt(snapshot.excerpt);
    setCoverImageUrl(snapshot.coverImageUrl);
    setCategoryId(snapshot.categoryId);
    setSelectedTagIds(snapshot.selectedTagIds);
    setContentJson(snapshot.contentJson);
    setContentHtml(snapshot.contentHtml);
    setInitialEditorContent(
      snapshot.contentJson || snapshot.contentHtml || null
    );
    setEditorContentRevision((revision) => revision + 1);
  }, []);

  const loadLocalDraft = useCallback(() => {
    const localDraft = restoreLocalDraft(
      draftStorageKey,
      getServerDraftSnapshot(existingPost)
    );

    if (!localDraft.restored) {
      setFormError("No saved local draft is available to load.");
      return;
    }

    applyDraftSnapshot(localDraft.snapshot);
    setSlugManuallyEdited(
      Boolean(postId || localDraft.snapshot.slug)
    );
    markUnsavedChanges();
    setIsLocalDraftRestored(true);
    setFormError("");
  }, [
    applyDraftSnapshot,
    draftStorageKey,
    existingPost,
    markUnsavedChanges,
    postId,
  ]);

  const discardLocalChanges = useCallback(() => {
    if (!removeLocalDraft(draftStorageKey)) {
      setFormError(
        "Could not discard the local draft backup. Please try again."
      );
      return;
    }

    const serverSnapshot = getServerDraftSnapshot(existingPost);
    applyDraftSnapshot(serverSnapshot);
    setSlugManuallyEdited(Boolean(postId));
    setHasUnsavedChanges(false);
    setIsLocalDraftRestored(false);
    setFormError("");
    setStatusMessage("Local changes discarded.");
  }, [applyDraftSnapshot, draftStorageKey, existingPost, postId]);

  const handleTitleChange = (event) => {
    const nextTitle = event.target.value;

    markUnsavedChanges();
    setTitle(nextTitle);

    if (!slugManuallyEdited) {
      setSlug(slugify(nextTitle));
    }

    setFormError("");
  };

  const handleSlugChange = (event) => {
    markUnsavedChanges();
    setSlugManuallyEdited(true);
    setSlug(slugify(event.target.value));
  };

  const handleToggleTag = (tagId) => {
    if (!canEditThisPost) return;

    markUnsavedChanges();
    const normalizedId = String(tagId);

    setSelectedTagIds((previous) =>
      previous.includes(normalizedId)
        ? previous.filter((id) => id !== normalizedId)
        : [...previous, normalizedId]
    );
  };

  const handleCoverUpload = async (event) => {
    const file = event.target.files?.[0];

    event.target.value = "";

    if (!file || !canEditThisPost) return;

    const allowedTypes = [
      "image/jpeg",
      "image/png",
      "image/webp",
      "image/gif",
    ];

    if (!allowedTypes.includes(file.type)) {
      setFormError(
        "Please select a JPEG, PNG, WebP or GIF image."
      );
      return;
    }

    markUnsavedChanges();
    setFormError("");
    setStatusMessage("");
    setIsUploadingCover(true);

    try {
      const asset = await uploadImageToCloudinary(file);

      if (!asset?.secure_url) {
        throw new Error(
          "Image upload did not return a valid URL."
        );
      }

      markUnsavedChanges();
      setCoverImageUrl(asset.secure_url);

      setStatusMessage(
        "Cover image uploaded successfully."
      );
    } catch (error) {
      if (error?.uploadedAsset?.secure_url) {
        markUnsavedChanges();
        setCoverImageUrl(error.uploadedAsset.secure_url);
      }

      setFormError(
        error?.code === "ECONNABORTED" ||
        error?.message?.toLowerCase().includes("timeout")
          ? "We couldn't upload your cover image right now. Please try again."
          : "We couldn't upload your cover image. Please try again."
      );
    } finally {
      setIsUploadingCover(false);
    }
  };

  const buildPayload = () => {
    const normalizedTitle = title.trim();

    if (!normalizedTitle) {
      throw new Error("Post title is required.");
    }

    if (normalizedTitle.length > 220) {
      throw new Error("Post title cannot exceed 220 characters.");
    }

    return {
      title: normalizedTitle,

      slug: (slug || slugify(title)).trim(),

      excerpt: excerpt.trim(),

      cover_image_url: coverImageUrl || "",

      category_id: categoryId || null,

      tag_ids: selectedTagIds,

      content_json: contentJson ?? {
        type: "doc",
        content: [],
      },

      content_html: contentHtml || "",
    };
  };

  const invalidatePostQueries = async (savedId) => {
    const invalidations = [
      queryClient.invalidateQueries({
        queryKey: ["posts"],
      }),
      queryClient.invalidateQueries({
        queryKey: ["post-stats"],
      }),
    ];

    if (savedId) {
      invalidations.push(
        queryClient.invalidateQueries({
          queryKey: [
            "post",
            publicationSlug,
            String(savedId),
          ],
        })
      );
    }

    await Promise.all(invalidations);
  };

  const createCategoryMutation = useMutation({
    mutationFn: (name) => {
      if (!canManageCategories) {
        throw new Error(
          "You cannot create categories."
        );
      }

      return createCategory(name);
    },

    onSuccess: (created) => {
      setNewCategoryName("");
      setShowNewCategory(false);

      queryClient.invalidateQueries({
        queryKey: ["categories", publicationSlug],
      });

      if (created?.id != null) {
        markUnsavedChanges();
        setCategoryId(String(created.id));
      }

      setFormError("");
      setStatusMessage(
        "Category created successfully."
      );
    },

    onError: (error) => {
      setFormError(normalizeError(error));
      setStatusMessage("");
    },
  });

  const createTagMutation = useMutation({
    mutationFn: (name) => {
      if (!canManageTags) {
        throw new Error("You cannot create tags.");
      }

      return createTag(name);
    },

    onSuccess: (created) => {
      setNewTagName("");

      queryClient.invalidateQueries({
        queryKey: ["tags", publicationSlug],
      });

      if (created?.id != null) {
        const newId = String(created.id);
        markUnsavedChanges();

        setSelectedTagIds((previous) =>
          previous.includes(newId)
            ? previous
            : [...previous, newId]
        );
      }

      setFormError("");
      setStatusMessage("Tag created successfully.");
    },

    onError: (error) => {
      setFormError(normalizeError(error));
      setStatusMessage("");
    },
  });

  const saveMutation = useMutation({
    mutationFn: async () => {
      if (!canEditThisPost) {
        throw new Error(
          "You do not have permission to edit this post."
        );
      }

      const payload = buildPayload();

      if (isEditMode) {
        return updatePost(postId, payload);
      }

      return createPost({
        ...payload,
        status: "draft",
      });
    },

    onSuccess: async (saved) => {
      setFormError("");
      setStatusMessage("Draft saved successfully.");
      setLastSavedAt(new Date());
      clearBackupAfterSuccess();

      await invalidatePostQueries(saved?.id);

      if (!isEditMode && saved?.id) {
        navigate(
          `/dashboard/posts/${saved.id}/edit`,
          { replace: true }
        );
      }
    },

    onError: (error) => {
      setStatusMessage("");
      setFormError(normalizeError(error));
    },
  });
  const publishMutation = useMutation({
    mutationFn: async () => {
      if (!canEditThisPost || !canPublish) {
        throw new Error(
          "You do not have permission to publish posts."
        );
      }

      const payload = buildPayload();

      const saved = isEditMode
        ? await updatePost(postId, payload)
        : await createPost(payload);

      clearBackupAfterSuccess();

      if (!saved?.id) {
        throw new Error(
          "Post was saved but its ID was not returned."
        );
      }

      return publishPost(saved.id);
    },

    onSuccess: async (published) => {
      setFormError("");
      setStatusMessage("Post published successfully.");
      setLastSavedAt(new Date());
      clearBackupAfterSuccess();

      const invalidation = invalidatePostQueries(published?.id);
      navigate("/dashboard/posts");
      await invalidation;
    },

    onError: (error) => {
      setStatusMessage("");
      setFormError(normalizeError(error));
    },
  });

  const scheduleMutation = useMutation({
    mutationFn: async () => {
      if (!canEditThisPost || !canPublish) {
        throw new Error(
          "You do not have permission to schedule posts."
        );
      }

      if (!scheduledFor) {
        throw new Error(
          "Please select a scheduling date and time."
        );
      }

      const scheduledDate = new Date(scheduledFor);

      if (Number.isNaN(scheduledDate.getTime())) {
        throw new Error(
          "Please enter a valid scheduling date."
        );
      }

      if (scheduledDate <= new Date()) {
        throw new Error(
          "Scheduling time must be in the future."
        );
      }

      const payload = buildPayload();

      const saved = isEditMode
        ? await updatePost(postId, payload)
        : await createPost(payload);

      clearBackupAfterSuccess();

      if (!saved?.id) {
        throw new Error(
          "Post was saved but its ID was not returned."
        );
      }

      return schedulePost(
        saved.id,
        scheduledDate.toISOString()
      );
    },

    onSuccess: async (scheduled) => {
      setFormError("");
      setStatusMessage("Post scheduled successfully.");
      setLastSavedAt(new Date());
      clearBackupAfterSuccess();

      setShowSchedulePicker(false);

      const invalidation = invalidatePostQueries(scheduled?.id);
      navigate("/dashboard/posts");
      await invalidation;
    },

    onError: (error) => {
      setStatusMessage("");
      setFormError(normalizeError(error));
    },
  });

  const isSaving =
    saveMutation.isPending ||
    publishMutation.isPending ||
    scheduleMutation.isPending;
  const isBusy =
    isSaving ||
    createCategoryMutation.isPending ||
    createTagMutation.isPending ||
    isUploadingCover;
  const parsedScheduledFor = scheduledFor
    ? new Date(scheduledFor)
    : null;
  const isScheduleDateValid = Boolean(
    parsedScheduledFor &&
    !Number.isNaN(parsedScheduledFor.getTime()) &&
    parsedScheduledFor > new Date()
  );
  const canConfirmSchedule =
    isScheduleDateValid && Boolean(title.trim()) && !isBusy;

  if (!activePublication) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white p-4">
        <div className="w-full max-w-xl rounded-lg border border-neutral-200 bg-white p-8 text-center">
          <h2 className="font-display text-2xl font-normal text-neutral-900">
            No publication selected
          </h2>

          <p className="mt-2 text-sm text-neutral-500">
            Select a publication before creating or editing posts.
          </p>

          <Link
            to="/dashboard/posts"
            className="mt-4 inline-flex text-sm font-medium text-neutral-900 hover:underline"
          >
            Back to Posts
          </Link>
        </div>
      </div>
    );
  }

  if (isEditMode && existingPost && !canEditThisPost) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-white p-4">
        <div className="w-full max-w-xl rounded-lg border border-neutral-200 bg-white p-6">
          <h2 className="font-display text-xl text-neutral-900">
            Permission denied
          </h2>

          <p className="mt-2 text-sm text-neutral-500">
            You do not have permission to edit this post.
          </p>

          <Link
            to="/dashboard/posts"
            className="mt-4 inline-flex text-sm font-medium text-neutral-900 hover:underline"
          >
            Back to Posts
          </Link>
        </div>
      </div>
    );
  }

  const postStatus = getPostStatus(existingPost);
  const authorLabel =
    existingPost?.author?.name ||
    existingPost?.author_name ||
    user?.full_name ||
    user?.email ||
    "Current user";
  const visibilityLabel =
    postStatus === "published"
      ? "Public"
      : postStatus === "scheduled"
        ? "Public when scheduled"
        : "Team members only";

  return (
    <div className="flex h-dvh min-h-0 w-full min-w-0 flex-col overflow-hidden bg-white text-stone-900">
      <header className="sticky top-0 z-30 flex shrink-0 flex-col gap-2 border-b border-stone-200 bg-white/95 px-3 py-2 backdrop-blur sm:flex-row sm:items-center sm:justify-between sm:gap-3 sm:px-5">
        <div className="flex min-w-0 flex-wrap items-center gap-x-2 gap-y-1 sm:flex-1 sm:gap-3">
          <Link
            to="/dashboard/posts"
            className="inline-flex shrink-0 items-center gap-1 rounded px-2 py-1.5 text-xs font-medium text-stone-600 transition hover:bg-stone-100 hover:text-stone-900"
            aria-label="Back to posts"
          >
            <ArrowLeft size={16} />
            <span className="hidden sm:inline">Posts</span>
          </Link>

          <div className="flex min-w-0 items-center gap-2">
            <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded bg-stone-100 text-[10px] font-semibold uppercase text-stone-700">
              {activePublication.name
                .split(/\s+/)
                .map((part) => part[0])
                .join("")
                .slice(0, 2)}
            </span>
            <span className="max-w-32 truncate text-xs font-medium text-stone-700 sm:max-w-48">
              {activePublication.name}
            </span>
          </div>

          <span className="rounded-full bg-stone-100 px-2 py-1 text-[10px] font-semibold tracking-wide text-stone-600">
            {postStatus.toUpperCase()}
          </span>

          <span className="hidden text-[11px] text-stone-500 lg:inline">
            {lastSavedAt
              ? `Saved ${formatSavedTime(lastSavedAt)}`
              : "Unsaved"}
          </span>

          <span className="hidden whitespace-nowrap text-[11px] text-stone-500 sm:inline">
            {wordCount.toLocaleString()} words
          </span>
        </div>

        <div className="flex w-full min-w-0 flex-wrap items-center justify-end gap-1.5 sm:w-auto sm:shrink-0">
          <button
            type="button"
            onClick={() => setIsMetadataOpen((open) => !open)}
            aria-expanded={isMetadataOpen}
            aria-controls="post-metadata"
            className="rounded border border-stone-300 px-2.5 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-50 lg:hidden"
          >
            Metadata
          </button>

          <button
            type="button"
            onClick={() => saveMutation.mutate()}
            disabled={isBusy || !title.trim() || !canEditThisPost}
            className="inline-flex items-center gap-1.5 rounded border border-stone-300 bg-white px-2.5 py-1.5 text-xs font-medium text-stone-800 transition hover:bg-stone-50 disabled:opacity-50 sm:px-3"
          >
            {saveMutation.isPending ? (
              <LoaderCircle size={14} className="animate-spin" />
            ) : (
              <Save size={14} />
            )}
            <span className="hidden sm:inline">Save Draft</span>
            <span className="sm:hidden">Save</span>
          </button>

          {canPublish && canEditThisPost && (
            <>
              <button
                type="button"
                onClick={() => setShowSchedulePicker((prev) => !prev)}
                disabled={isBusy}
                className="inline-flex items-center gap-1.5 rounded border border-stone-300 bg-white px-2.5 py-1.5 text-xs font-medium text-stone-800 transition hover:bg-stone-50 disabled:opacity-50 sm:px-3"
              >
                <CalendarClock size={14} />
                <span className="hidden sm:inline">Schedule...</span>
                <span className="sm:hidden">Schedule</span>
              </button>

              <button
                type="button"
                onClick={() => publishMutation.mutate()}
                disabled={isBusy || !title.trim()}
                className="inline-flex items-center gap-1.5 rounded bg-neutral-900 px-2.5 py-1.5 text-xs font-medium text-white transition enabled:hover:bg-neutral-800 disabled:bg-neutral-300 disabled:text-neutral-500 disabled:opacity-100 sm:px-3"
              >
                {publishMutation.isPending ? (
                  <LoaderCircle size={14} className="animate-spin" />
                ) : (
                  <Send size={14} />
                )}
                Publish
              </button>
            </>
          )}

        </div>
      </header>

      {isMetadataOpen && (
        <button
          type="button"
          onClick={() => setIsMetadataOpen(false)}
          className="fixed inset-0 z-30 bg-black/30 lg:hidden"
          aria-label="Close article metadata"
        />
      )}

      <div className="flex min-h-0 min-w-0 flex-1 flex-col overflow-hidden lg:flex-row">
        <main className="min-h-0 min-w-0 flex-1 overflow-x-hidden overflow-y-auto overscroll-contain">

          <TiptapEditor
            key={editorContentRevision}
            initialContent={initialEditorContent}
            value={contentJson ?? initialEditorContent}
            disabled={!canEditThisPost || isSaving}
            onStatsChange={handleEditorStatsChange}
            onChange={({ content_json, content_html }) => {
              markUnsavedChanges();
              setContentJson(content_json);
              setContentHtml(content_html);
            }}
            toolbarAfterSlot={
              <>
                {statusMessage && (
                  <div
                    role="status"
                    className="flex items-center justify-between gap-3 border-b border-emerald-100 bg-emerald-50 px-4 py-2 text-sm text-emerald-800 sm:px-6"
                  >
                    <div className="flex min-w-0 items-center gap-2">
                      <Check size={17} className="shrink-0" />
                      <p className="min-w-0 break-words">{statusMessage}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setStatusMessage("")}
                      aria-label="Dismiss status message"
                      className="shrink-0 text-emerald-800 hover:text-emerald-950"
                    >
                      <X size={16} aria-hidden="true" />
                    </button>
                  </div>
                )}

                {formError && (
                  <div
                    role="alert"
                    className="flex items-start justify-between gap-3 border-b border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800 sm:px-6"
                  >
                    <div className="flex min-w-0 items-start gap-2">
                      <AlertCircle
                        size={17}
                        className="mt-0.5 shrink-0 text-rose-600"
                      />
                      <p className="min-w-0 break-words">{formError}</p>
                    </div>
                    <button
                      type="button"
                      onClick={() => setFormError("")}
                      aria-label="Dismiss error message"
                      className="shrink-0 text-rose-700 hover:text-rose-900"
                    >
                      <X size={16} aria-hidden="true" />
                    </button>
                  </div>
                )}

                {isLocalDraftRestored && (
                  <div
                    role="status"
                    className="flex flex-col justify-between gap-2 border-b border-amber-200 bg-amber-50 px-4 py-2.5 text-sm text-amber-950 sm:flex-row sm:items-center sm:px-6"
                  >
                    <p className="min-w-0 break-words">
                      Restored an unsaved local draft. Save it to keep these changes.
                    </p>
                    <div className="flex shrink-0 items-center gap-4">
                      <button
                        type="button"
                        onClick={loadLocalDraft}
                        disabled={isSaving || isUploadingCover}
                        className="font-medium underline underline-offset-2 disabled:opacity-50"
                      >
                        Load draft again
                      </button>
                      <button
                        type="button"
                        onClick={discardLocalChanges}
                        disabled={isSaving || isUploadingCover}
                        className="font-medium underline underline-offset-2 disabled:opacity-50"
                      >
                        Discard local changes
                      </button>
                    </div>
                    <button
                      type="button"
                      onClick={() => setIsLocalDraftRestored(false)}
                      aria-label="Dismiss local draft notice"
                      className="shrink-0 self-start text-amber-900 hover:text-amber-950 sm:self-center"
                    >
                      <X size={16} aria-hidden="true" />
                    </button>
                  </div>
                )}

                {showSchedulePicker && canPublish && canEditThisPost && (
                  <section className="border-b border-neutral-200 bg-[#f8f7f4] px-4 py-4 sm:px-6">
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <div className="flex items-center gap-2">
                          <CalendarClock size={18} className="text-stone-700" />
                          <h2 className="font-display text-lg font-normal text-stone-900">
                            Schedule Publication
                          </h2>
                        </div>
                        <p className="mt-1 text-sm text-stone-600">
                          Choose when this post should become publicly visible.
                        </p>
                      </div>
                      <button
                        type="button"
                        onClick={() => setShowSchedulePicker(false)}
                        aria-label="Close schedule panel"
                        title="Cancel scheduling"
                        className="rounded p-1.5 text-stone-500 transition hover:bg-stone-200/70 hover:text-stone-900"
                      >
                        <X size={17} />
                      </button>
                    </div>

                    <div className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-center">
                      <div className="flex items-center gap-2">
                        <input
                          type="datetime-local"
                          value={scheduledFor}
                          onChange={(event) =>
                            setScheduledFor(event.target.value)
                          }
                          min={toLocalDatetimeInput(new Date().toISOString())}
                          className="min-w-0 rounded border border-neutral-300 bg-white px-3 py-2 text-sm text-stone-900"
                        />
                        <span className="whitespace-nowrap text-xs text-stone-500">
                          Local time
                        </span>
                      </div>

                      <button
                        type="button"
                        onClick={() => scheduleMutation.mutate()}
                        disabled={!canConfirmSchedule}
                        className={`rounded px-4 py-2 text-sm font-medium transition disabled:cursor-not-allowed ${
                          canConfirmSchedule
                            ? "bg-neutral-900 text-white hover:bg-neutral-800"
                            : "bg-neutral-200 text-neutral-500"
                        }`}
                      >
                        {scheduleMutation.isPending
                          ? "Scheduling..."
                          : "Confirm Schedule"}
                      </button>
                    </div>
                  </section>
                )}
              </>
            }
            headerSlot={
              <div className="mb-8 border-b border-neutral-100 pb-5">
                <label className="sr-only" htmlFor="post-title">
                  Post title
                </label>
                <input
                  id="post-title"
                  type="text"
                  value={title}
                  onChange={handleTitleChange}
                  disabled={!canEditThisPost || isSaving}
                  maxLength={220}
                  placeholder="Article title..."
                  className="min-h-[1.25em] w-full overflow-visible border-0 bg-transparent p-0 font-serif text-3xl font-normal leading-tight tracking-tight text-stone-900 outline-none placeholder:text-stone-300 focus:placeholder:text-transparent focus:ring-0 disabled:bg-transparent sm:text-4xl"
                />
                <label className="sr-only" htmlFor="post-excerpt">
                  Post subtitle or excerpt
                </label>
                <textarea
                  id="post-excerpt"
                  rows={2}
                  value={excerpt}
                  onChange={(event) => {
                    markUnsavedChanges();
                    setExcerpt(event.target.value);
                  }}
                  disabled={!canEditThisPost || isSaving}
                  maxLength={500}
                  placeholder="Subtitle"
                  className="mt-3 min-h-12 w-full resize-none border-0 bg-transparent p-0 text-base leading-tight text-stone-500 outline-none placeholder:text-stone-300 focus:placeholder:text-transparent focus:ring-0 disabled:bg-transparent"
                />
              </div>
            }
          />
        </main>

        <aside
          id="post-metadata"
          className={`${
            isMetadataOpen ? "block" : "hidden"
          } fixed inset-x-0 bottom-0 z-40 max-h-[85vh] w-full shrink-0 overflow-y-auto rounded-t-xl border-t border-stone-200 bg-stone-50/60 lg:static lg:block lg:h-full lg:max-h-none lg:w-80 lg:rounded-none lg:overflow-y-auto lg:border-l lg:border-t-0`}
        >
          <div className="space-y-6 p-5">
            <div className="flex items-center justify-between">
              <h2 className="font-display text-xl font-normal text-stone-900">
                Article Metadata
              </h2>
              <button
                type="button"
                onClick={() => setIsMetadataOpen(false)}
                className="rounded p-1.5 text-stone-500 hover:bg-stone-200 hover:text-stone-900 lg:hidden"
                aria-label="Close article metadata"
              >
                <X size={18} />
              </button>
            </div>

            <section>
              <label
                htmlFor="post-slug"
                className="mb-2 block text-xs font-medium text-stone-600"
              >
                URL slug
              </label>
              <div className="flex h-9 min-w-0 items-center rounded border border-stone-200 bg-white px-2.5">
                <span className="shrink-0 truncate text-[10px] text-stone-400">
                  /{publicationSlug}/
                </span>
                <input
                  id="post-slug"
                  type="text"
                  value={slug}
                  onChange={handleSlugChange}
                  disabled={!canEditThisPost || isSaving}
                  className="h-full min-w-0 flex-1 bg-transparent px-1.5 font-mono text-xs text-stone-800 outline-none disabled:opacity-60"
                />
              </div>
            </section>

            <section>
              <h3 className="mb-2 text-xs font-medium text-stone-600">
                Cover image
              </h3>
              {coverImageUrl ? (
                <div className="space-y-2">
                  <img
                    src={coverImageUrl}
                    alt="Post cover"
                    className="h-36 w-full rounded border border-stone-200 object-cover"
                  />
                  {canEditThisPost && (
                    <div className="flex items-center justify-between text-xs">
                      <button
                        type="button"
                        onClick={() => coverInputRef.current?.click()}
                        disabled={!canEditThisPost || isBusy}
                        className="font-medium text-stone-700 hover:text-stone-900 disabled:opacity-50"
                      >
                        {isUploadingCover ? "Uploading..." : "Replace Image"}
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          markUnsavedChanges();
                          setCoverImageUrl("");
                        }}
                        disabled={!canEditThisPost || isSaving}
                        className="inline-flex items-center gap-1 font-medium text-rose-600 hover:text-rose-700 disabled:opacity-50"
                      >
                        <Trash2 size={13} />
                        Remove
                      </button>
                    </div>
                  )}
                </div>
              ) : (
                <button
                  type="button"
                  onClick={() => coverInputRef.current?.click()}
                  disabled={!canEditThisPost || isBusy}
                  className="flex w-full flex-col items-center justify-center gap-2 rounded border border-dashed border-stone-300 bg-white px-3 py-6 text-xs text-stone-500 transition hover:border-stone-400 hover:bg-stone-50 disabled:opacity-50"
                >
                  {isUploadingCover ? (
                    <LoaderCircle size={20} className="animate-spin" />
                  ) : (
                    <ImagePlus size={20} />
                  )}
                  <span>
                    {isUploadingCover
                      ? "Uploading cover..."
                      : "Upload Cover Image"}
                  </span>
                  <span className="text-[10px] text-stone-400">
                    JPEG, PNG, WebP or GIF
                  </span>
                </button>
              )}
              <input
                ref={coverInputRef}
                type="file"
                accept="image/jpeg,image/png,image/webp,image/gif"
                onChange={handleCoverUpload}
                disabled={!canEditThisPost || isUploadingCover}
                className="hidden"
              />
            </section>

            <section>
              <div className="mb-2 flex items-center justify-between gap-2">
                <label
                  htmlFor="post-category"
                  className="text-xs font-medium text-stone-600"
                >
                  Category
                </label>
                {canEditThisPost && canManageCategories && (
                  <button
                    type="button"
                      onClick={() => setShowNewCategory((show) => !show)}
                    className="text-[11px] font-medium text-stone-600 hover:text-stone-900"
                  >
                    + New category
                  </button>
                )}
              </div>
              <select
                id="post-category"
                value={categoryId}
                onChange={(event) => {
                  markUnsavedChanges();
                  setCategoryId(event.target.value);
                }}
                disabled={
                  !canEditThisPost ||
                  isSaving ||
                  categoriesLoading
                }
                className="w-full rounded border border-stone-200 bg-white px-2.5 py-2 text-xs text-stone-800 outline-none focus:border-stone-500 disabled:bg-stone-100"
              >
                <option value="">Uncategorized</option>
                {categories.map((category) => (
                  <option key={category.id} value={category.id}>
                    {category.name}
                  </option>
                ))}
              </select>
              {canEditThisPost &&
                canManageCategories &&
                showNewCategory && (
                  <div className="mt-2 flex gap-2">
                    <input
                      type="text"
                      value={newCategoryName}
                      onChange={(event) => setNewCategoryName(event.target.value)}
                      placeholder="Category name..."
                      className="min-w-0 flex-1 rounded border border-stone-200 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-stone-500"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        if (newCategoryName.trim()) {
                          createCategoryMutation.mutate(newCategoryName.trim());
                        }
                      }}
                      disabled={isBusy || !newCategoryName.trim()}
                      aria-label="Create category"
                      className="flex items-center justify-center rounded bg-neutral-900 px-2.5 text-white transition enabled:hover:bg-neutral-800 disabled:bg-neutral-300 disabled:text-neutral-500 disabled:opacity-100"
                    >
                      {createCategoryMutation.isPending ? (
                        <LoaderCircle size={14} className="animate-spin" />
                      ) : (
                        <Plus size={14} />
                      )}
                    </button>
                  </div>
                )}
            </section>

            <section>
              <h3 className="mb-2 text-xs font-medium text-stone-600">
                Tags
              </h3>
              {tagsLoading ? (
                <div className="flex items-center gap-2 text-xs text-stone-500">
                  <LoaderCircle size={13} className="animate-spin" />
                  Loading tags...
                </div>
              ) : tags.length > 0 ? (
                <div className="flex flex-wrap gap-1.5">
                  {tags.map((tag) => {
                    const selected = selectedTagIds.includes(String(tag.id));
                    return (
                      <button
                        key={tag.id}
                        type="button"
                        disabled={!canEditThisPost || isSaving}
                        aria-pressed={selected}
                        onClick={() => handleToggleTag(tag.id)}
                        className={`rounded-full border px-2.5 py-1 text-[11px] font-medium transition ${
                          selected
                            ? "border-stone-900 bg-stone-900 text-white"
                            : "border-stone-200 bg-white text-stone-600 hover:border-stone-400"
                        } disabled:opacity-50`}
                      >
                        #{tag.name}
                      </button>
                    );
                  })}
                </div>
              ) : (
                <p className="text-xs text-stone-500">
                  No tags created yet.
                </p>
              )}
              {canEditThisPost && canManageTags && (
                <div className="mt-2 flex gap-2">
                  <input
                    type="text"
                    value={newTagName}
                    onChange={(event) => setNewTagName(event.target.value)}
                    placeholder="New tag..."
                    className="min-w-0 flex-1 rounded border border-stone-200 bg-white px-2.5 py-1.5 text-xs outline-none focus:border-stone-500"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      if (newTagName.trim()) {
                        createTagMutation.mutate(newTagName.trim());
                      }
                    }}
                    disabled={isBusy || !newTagName.trim()}
                    aria-label="Create tag"
                    className="flex items-center justify-center rounded bg-neutral-900 px-2.5 text-white transition enabled:hover:bg-neutral-800 disabled:bg-neutral-300 disabled:text-neutral-500 disabled:opacity-100"
                  >
                    {createTagMutation.isPending ? (
                      <LoaderCircle size={14} className="animate-spin" />
                    ) : (
                      <Plus size={14} />
                    )}
                  </button>
                </div>
              )}
            </section>

            <section className="border-t border-stone-200 pt-4">
              <h3 className="mb-3 text-xs font-medium text-stone-600">
                Publication details
              </h3>
              <dl className="space-y-2.5 text-xs">
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-stone-500">Author</dt>
                  <dd className="max-w-40 truncate text-right font-medium text-stone-800">
                    {authorLabel}
                  </dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-stone-500">Visibility</dt>
                  <dd className="text-right font-medium text-stone-800">
                    {visibilityLabel}
                  </dd>
                </div>
                <div className="flex items-start justify-between gap-3">
                  <dt className="text-stone-500">Role</dt>
                  <dd className="text-right font-medium capitalize text-stone-800">
                    {role || "Member"}
                  </dd>
                </div>
              </dl>
            </section>
          </div>
        </aside>
      </div>
    </div>
  );
}