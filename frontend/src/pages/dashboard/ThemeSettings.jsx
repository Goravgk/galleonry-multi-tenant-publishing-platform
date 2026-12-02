
import {
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { Link, useNavigate } from "react-router";

import {
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";

import {
  AlertCircle,
  CheckCircle2,
  Eye,
  LoaderCircle,
  Monitor,
  Save,
  Smartphone,
  Trash2,
  Upload,
  X,
} from "lucide-react";

import publicationsApi from "../../api/publications";
import { listPublicPosts } from "../../api/publicBlog";

import { useActivePublication } from "../../context/ActivePublicationContextValue";

import { uploadImageToCloudinary } from "../../utils/cloudinaryUpload";
import { PublicBlogReader } from "../../components/PublicBlog";
import {
  ACCENT_PRESETS,
  DEFAULT_THEME,
  FONT_PAIRINGS,
  HEADER_STYLES,
  SURFACE_TONES,
} from "../../utils/themePresets";

function getErrorMessage(error) {
  const data = error?.response?.data;

  if (typeof data === "string") {
    return data;
  }

  if (data && typeof data === "object") {
    if (typeof data.detail === "string") {
      return data.detail;
    }

    if (
      Array.isArray(data.non_field_errors) &&
      data.non_field_errors.length
    ) {
      return data.non_field_errors.join(" ");
    }

    const messages = Object.entries(data).flatMap(
      ([field, value]) => {
        const values = Array.isArray(value)
          ? value
          : [value];

        return values
          .filter((item) => typeof item === "string")
          .map((item) =>
            field === "detail"
              ? item
              : `${field}: ${item}`
          );
      }
    );

    if (messages.length) {
      return messages.join(" ");
    }
  }

  return (
    error?.message ||
    "Something went wrong. Please try again."
  );
}

function InlineError({ children }) {
  if (!children) return null;

  return (
    <div
      role="alert"
      className="flex items-start gap-2 rounded border border-red-200 bg-red-50 p-3 text-sm text-red-700"
    >
      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />

      <span>{children}</span>
    </div>
  );
}

function InlineSuccess({ children }) {
  if (!children) return null;

  return (
    <div
      role="status"
      className="flex items-start gap-2 rounded border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-700"
    >
      <CheckCircle2 className="h-4 w-4 shrink-0" />

      <span>{children}</span>
    </div>
  );
}

export default function ThemeSettings() {
  const navigate = useNavigate();

  const queryClient = useQueryClient();

  const fileInputRef = useRef(null);

  const {
    activePublication,
    activePublicationSlug,
    can,
    refetchPublications,
  } = useActivePublication();

  const slug =
    activePublicationSlug ||
    activePublication?.slug;

  const canUpdateProfile = Boolean(
    can?.("publication:update")
  );

  const canUpdateTheme = Boolean(
    can?.("theme:update")
  );

  const canDeletePublication = Boolean(
    can?.("publication:delete")
  );

  const canAccessPage =
    canUpdateProfile || canUpdateTheme;

  const queryKey = useMemo(
    () => ["publication-detail", slug],
    [slug]
  );

  const {
    data: publication,
    isLoading,
    isError,
    error,
    refetch,
  } = useQuery({
    queryKey,

    queryFn: () =>
      publicationsApi.getBySlug(slug),

    enabled: Boolean(
      slug && canAccessPage
    ),

    staleTime: 30 * 1000,
  });

  const {
    data: previewPostsResponse,
    isLoading: isPreviewPostsLoading,
    isError: isPreviewPostsError,
  } = useQuery({
    queryKey: ["public-preview-posts", slug, 3],
    queryFn: () => listPublicPosts(slug, { page_size: 3 }),
    enabled: Boolean(slug),
    staleTime: 60 * 1000,
  });

  const previewPosts = Array.isArray(previewPostsResponse)
    ? previewPostsResponse.slice(0, 3)
    : (previewPostsResponse?.results || []).slice(0, 3);

  const [name, setName] = useState("");

  const [description, setDescription] =
    useState("");

  const [logoUrl, setLogoUrl] = useState("");

  const [logoPreviewUrl, setLogoPreviewUrl] =
    useState("");

  const logoObjectUrlRef = useRef(null);

  const [theme, setTheme] =
    useState(DEFAULT_THEME);

  const [themeFieldKey, setThemeFieldKey] =
    useState("theme");

  const [hydratedPublication, setHydratedPublication] =
    useState(null);

  const [isUploadingLogo, setIsUploadingLogo] =
    useState(false);

  const [saveError, setSaveError] =
    useState("");

  const [saveSuccess, setSaveSuccess] =
    useState("");

  const [deleteConfirmName, setDeleteConfirmName] =
    useState("");

  const [deleteError, setDeleteError] =
    useState("");

  const [isPreviewOpen, setIsPreviewOpen] =
    useState(false);

  const [previewWidth, setPreviewWidth] =
    useState("desktop");

  useEffect(() => {
    if (!isPreviewOpen) return undefined;

    const handleKeyDown = (event) => {
      if (event.key === "Escape") {
        setIsPreviewOpen(false);
      }
    };

    window.addEventListener("keydown", handleKeyDown);

    return () =>
      window.removeEventListener("keydown", handleKeyDown);
  }, [isPreviewOpen]);

  if (publication && hydratedPublication !== publication) {
    setName(publication.name || "");

    setDescription(
      publication.description || ""
    );

    setLogoUrl(
      publication.logo_url ||
      publication.cover_image_url ||
      ""
    );

    const detectedKey =
      publication.theme_config !== undefined
        ? "theme_config"
        : "theme";

    setThemeFieldKey(detectedKey);

    const incomingTheme =
      publication.theme_config ||
      publication.theme ||
      {};

    setTheme({
      primary_color:
        incomingTheme.primary_color ||
        DEFAULT_THEME.primary_color,

      accent_color:
        incomingTheme.accent_color ||
        DEFAULT_THEME.accent_color,

      surface_tone:
        incomingTheme.surface_tone ||
        DEFAULT_THEME.surface_tone,

      font_pairing:
        incomingTheme.font_pairing ||
        DEFAULT_THEME.font_pairing,

      header_style:
        incomingTheme.header_style ||
        DEFAULT_THEME.header_style,
    });
    setHydratedPublication(publication);
  }

  useEffect(
    () => () => {
      if (logoObjectUrlRef.current) {
        URL.revokeObjectURL(logoObjectUrlRef.current);
      }
    },
    []
  );

  const hasUnsavedChanges = useMemo(() => {
    if (
      !publication ||
      hydratedPublication !== publication
    ) {
      return false;
    }

    const savedTheme =
      publication.theme_config ||
      publication.theme ||
      {};

    const normalizedSavedTheme = {
      primary_color:
        savedTheme.primary_color ||
        DEFAULT_THEME.primary_color,
      accent_color:
        savedTheme.accent_color ||
        DEFAULT_THEME.accent_color,
      surface_tone:
        savedTheme.surface_tone ||
        DEFAULT_THEME.surface_tone,
      font_pairing:
        savedTheme.font_pairing ||
        DEFAULT_THEME.font_pairing,
      header_style:
        savedTheme.header_style ||
        DEFAULT_THEME.header_style,
    };

    const profileChanged =
      canUpdateProfile &&
      (
        name !== (publication.name || "") ||
        description !== (publication.description || "") ||
        logoUrl !==
          (publication.logo_url ||
            publication.cover_image_url ||
            "")
      );

    const themeChanged =
      canUpdateTheme &&
      Object.keys(DEFAULT_THEME).some(
        (key) =>
          theme[key] !== normalizedSavedTheme[key]
      );

    return profileChanged || themeChanged;
  }, [
    publication,
    canUpdateProfile,
    canUpdateTheme,
    hydratedPublication,
    name,
    description,
    logoUrl,
    theme,
  ]);

  const updateMutation = useMutation({
    mutationFn: (payload) =>
      publicationsApi.update(slug, payload),

    onSuccess: async (updatedPublication) => {
      setSaveError("");

      setSaveSuccess(
        "Publication settings and theme saved successfully."
      );

      queryClient.setQueryData(
        queryKey,
        updatedPublication
      );

      await queryClient.invalidateQueries({
        queryKey: ["publications"],
      });

      if (
        typeof refetchPublications === "function"
      ) {
        await refetchPublications();
      }
    },

    onError: (err) => {
      setSaveSuccess("");

      setSaveError(
        getErrorMessage(err)
      );
    },
  });

  const deactivateMutation = useMutation({
    mutationFn: () =>
      publicationsApi.remove(slug),

    onSuccess: async () => {
      await queryClient.invalidateQueries({
        queryKey: ["publications"],
      });

      if (
        typeof refetchPublications === "function"
      ) {
        await refetchPublications();
      }

      navigate("/dashboard", {
        replace: true,
      });
    },

    onError: (err) => {
      setDeleteError(
        getErrorMessage(err)
      );
    },
  });

  const handleLogoUpload = async (event) => {
    const file = event.target.files?.[0];

    if (!file || !canUpdateProfile) return;

    if (file.size > 2 * 1024 * 1024) {
      setSaveError(
        "Logo must be smaller than 2MB."
      );

      event.target.value = "";
      return;
    }

    const allowedTypes = [
      "image/png",
      "image/jpeg",
      "image/webp",
      "image/svg+xml",
    ];

    if (!allowedTypes.includes(file.type)) {
      setSaveError(
        "Please upload a PNG, JPG, WebP, or SVG image."
      );

      event.target.value = "";
      return;
    }

    if (logoObjectUrlRef.current) {
      URL.revokeObjectURL(logoObjectUrlRef.current);
    }

    const objectUrl = URL.createObjectURL(file);
    logoObjectUrlRef.current = objectUrl;
    setLogoPreviewUrl(objectUrl);

    setSaveError("");
    setSaveSuccess("");

    setIsUploadingLogo(true);

    try {
      const uploadResult =
        await uploadImageToCloudinary(file, {
          resource_type: "branding",
          folder: `publications/${slug}/branding`,
        });

      const uploadedUrl =
        typeof uploadResult === "string"
          ? uploadResult
          : uploadResult?.secure_url ||
            uploadResult?.url ||
            "";

      if (!uploadedUrl) {
        throw new Error(
          "Upload succeeded, but no image URL was returned."
        );
      }

      setLogoUrl(uploadedUrl);

      URL.revokeObjectURL(objectUrl);
      logoObjectUrlRef.current = null;
      setLogoPreviewUrl("");

      setSaveSuccess(
        "Logo uploaded. Click Save Changes to persist."
      );
    } catch (err) {
      setSaveError(
        getErrorMessage(err)
      );
    } finally {
      setIsUploadingLogo(false);

      if (fileInputRef.current) {
        fileInputRef.current.value = "";
      }
    }
  };

  const handleSave = (event) => {
    event.preventDefault();

    setSaveError("");
    setSaveSuccess("");

    if (
      canUpdateProfile &&
      !name.trim()
    ) {
      setSaveError(
        "Publication name is required."
      );

      return;
    }

    const normalizedHex =
      /^#[0-9A-Fa-f]{6}$/.test(
        theme.primary_color
      )
        ? theme.primary_color
        : DEFAULT_THEME.primary_color;

    const normalizedAccentHex =
      /^#[0-9A-Fa-f]{6}$/.test(
        theme.accent_color
      )
        ? theme.accent_color
        : DEFAULT_THEME.accent_color;

    const payload = {};

    if (canUpdateProfile) {
      payload.name = name.trim();

      payload.description =
        description.trim();

      payload.logo_url =
        logoUrl || null;
    }

    if (canUpdateTheme) {
      const selectedSurface =
        SURFACE_TONES.find(
          (surface) =>
            surface.id === theme.surface_tone
        ) || SURFACE_TONES[0];
      const selectedFont =
        FONT_PAIRINGS.find(
          (font) =>
            font.id === theme.font_pairing
        ) || FONT_PAIRINGS[0];

      payload[themeFieldKey] = {
        ...theme,
        primary_color: normalizedHex,
        accent_color: normalizedAccentHex,
        background_color: selectedSurface.bg,
        text_color: selectedSurface.text,
        heading_font: selectedFont.headingFontName,
        body_font: selectedFont.bodyFontName,
      };
    }

    updateMutation.mutate(payload);
  };

  const handleResetDefaults = () => {
    const shouldReset = window.confirm(
      "Restore the theme defaults? Your changes will not be saved until you select Save Changes."
    );

    if (!shouldReset) return;

    setTheme({
      ...DEFAULT_THEME,
    });

    setSaveError("");

    setSaveSuccess(
      "Default theme restored. Click Save Changes to apply."
    );
  };

  if (!slug) {
    return (
      <div className="rounded border border-amber-200 bg-amber-50 p-6 text-sm text-amber-800">
        Select or create a publication to configure its theme and settings.
      </div>
    );
  }

  if (!canAccessPage) {
    return (
      <div className="rounded border border-red-200 bg-red-50 p-6 text-sm text-red-800">
        You do not have permission to edit settings or theme for this publication.
      </div>
    );
  }

  return (
    <div className="w-full bg-white text-[#141413] antialiased">

      <div className="min-w-0 flex flex-col">

          

          <header className="min-h-14 sticky top-0 z-20 bg-white border-b border-[#E5E5E3] px-3 sm:px-4 lg:px-8 flex items-center justify-between gap-2 shrink-0">

            <div className="flex min-w-0 items-center gap-3">
              <h1 className="text-sm font-medium text-[#141413] sm:text-base">
                Theme & Settings
              </h1>

              {hasUnsavedChanges && (
                <span className="rounded-full bg-[#F7F7F5] px-2.5 py-1 text-[11px] font-medium text-[#6E6D68]">
                  Unsaved changes
                </span>
              )}
            </div>

            

            <div className="flex shrink-0 items-center gap-1.5 sm:gap-2">

              <button
                type="button"
                onClick={() => setIsPreviewOpen(true)}
                className="inline-flex items-center gap-1.5 rounded border border-[#E5E5E3] bg-white px-2.5 py-2 text-xs font-medium text-[#141413] transition-colors hover:bg-[#F7F7F5] sm:gap-2 sm:px-4 sm:text-sm"
              >
                <Eye className="h-4 w-4" />
                Live Preview
              </button>

              <button
                type="submit"
                form="theme-settings-form"
                disabled={
                  isLoading ||
                  updateMutation.isPending ||
                  isUploadingLogo ||
                  !hasUnsavedChanges
                }
                className="inline-flex items-center gap-1.5 rounded bg-[#141413] px-2.5 py-2 text-xs font-medium text-white transition-colors hover:bg-[#B83A2D] disabled:cursor-not-allowed disabled:opacity-50 sm:gap-2 sm:px-4 sm:text-sm"
              >

                {updateMutation.isPending ? (
                  <LoaderCircle className="w-4 h-4 animate-spin" />
                ) : (
                  <Save className="w-4 h-4" />
                )}

                {updateMutation.isPending
                  ? "Saving..."
                  : "Save Changes"}

              </button>

            </div>

          </header>

          

          

          <main className="mx-auto w-full max-w-3xl px-4 py-8 sm:px-6 lg:px-8">

            

            <div className="space-y-3 mb-6">

              <InlineError>
                {saveError}
              </InlineError>

              <InlineSuccess>
                {saveSuccess}
              </InlineSuccess>

            </div>

            

            {isLoading ? (

              <div className="flex items-center justify-center border border-[#E5E5E3] bg-white py-20 text-sm text-[#6E6D68]">

                <LoaderCircle className="mr-2 h-5 w-5 animate-spin" />

                Loading publication settings...

              </div>

            ) : isError ? (

              <div className="border border-red-200 bg-red-50 p-6 rounded">

                <p className="font-semibold text-red-800">
                  Could not load publication settings.
                </p>

                <p className="mt-2 text-sm text-red-700">
                  {getErrorMessage(error)}
                </p>

                <button
                  type="button"
                  onClick={() => refetch()}
                  className="mt-4 bg-[#141413] text-white px-4 py-2 text-sm rounded hover:bg-[#B83A2D]"
                >
                  Try Again
                </button>

              </div>

            ) : (

              <form
                id="theme-settings-form"
                onSubmit={handleSave}
                className="flex flex-col gap-8"
              >

                

                <div className="flex flex-col gap-8">

                  

                  <section
                    aria-labelledby="branding-heading"
                    className="flex flex-col"
                  >

                    <div className="flex flex-col gap-1">

                      <h1
                        id="branding-heading"
                        className="font-medium text-[#141413] text-[15px]"
                      >
                        Branding & Publication Profile
                      </h1>

                      <p className="text-sm text-[#6E6D68]">
                        Configure how your publication appears in the public reader masthead and metadata.
                      </p>

                    </div>

                    <div className="flex flex-col gap-5 pt-4">

                      

                      <div className="flex flex-col gap-2">

                        <span className="text-sm font-medium text-[#141413]">
                          Publication Logo
                        </span>

                        <div className="flex items-center gap-4">

                          <div className="w-14 h-14 rounded border border-[#E5E5E3] bg-[#F7F7F5] flex items-center justify-center shrink-0 overflow-hidden">

                            {logoPreviewUrl || logoUrl ? (

                              <img
                                src={logoPreviewUrl || logoUrl}
                                alt={name || "Publication logo"}
                                className="w-full h-full object-cover"
                              />

                            ) : (

                              <span className="font-serif text-xl text-[#141413]">
                                {(name || slug || "P")
                                  .charAt(0)
                                  .toUpperCase()}
                              </span>

                            )}

                          </div>

                          <div className="flex flex-col gap-2">

                            <input
                              ref={fileInputRef}
                              type="file"
                              accept="image/png,image/jpeg,image/webp,image/svg+xml"
                              onChange={handleLogoUpload}
                              disabled={
                                !canUpdateProfile ||
                                isUploadingLogo
                              }
                              className="hidden"
                            />

                            <div className="flex items-center gap-3">

                              <button
                                type="button"
                                disabled={
                                  !canUpdateProfile ||
                                  isUploadingLogo
                                }
                                onClick={() =>
                                  fileInputRef.current?.click()
                                }
                                className="inline-flex items-center gap-2 border border-[#E5E5E3] hover:border-[#141413] bg-white px-3 py-2 text-sm font-medium text-[#141413] rounded transition-colors disabled:opacity-50"
                              >

                                {isUploadingLogo ? (
                                  <LoaderCircle className="w-4 h-4 animate-spin" />
                                ) : (
                                  <Upload className="w-4 h-4" />
                                )}

                                {isUploadingLogo
                                  ? "Uploading..."
                                  : "Replace Logo"}

                              </button>

                              {(logoPreviewUrl || logoUrl) && canUpdateProfile && (

                                <button
                                  type="button"
                                  onClick={() => {
                                    if (logoObjectUrlRef.current) {
                                      URL.revokeObjectURL(
                                        logoObjectUrlRef.current
                                      );
                                      logoObjectUrlRef.current = null;
                                    }
                                    setLogoPreviewUrl("");
                                    setLogoUrl("");
                                    setSaveSuccess(
                                      "Logo removed. Click Save Changes to persist."
                                    );
                                  }}
                                  className="text-sm text-[#6E6D68] hover:text-[#B83A2D] transition-colors"
                                >
                                  Remove
                                </button>

                              )}

                            </div>

                            <p className="text-xs text-[#6E6D68]">
                              PNG, JPG, SVG, or WebP up to 2MB. Recommended 256 × 256px.
                            </p>

                          </div>

                        </div>

                      </div>

                      

                      <div className="flex flex-col gap-1.5">

                        <label
                          htmlFor="publication-name"
                          className="text-sm font-medium text-[#141413]"
                        >
                          Publication Name
                        </label>

                        <input
                          id="publication-name"
                          type="text"
                          value={name}
                          onChange={(event) => {
                            setName(event.target.value);
                            setSaveError("");
                            setSaveSuccess("");
                          }}
                          disabled={!canUpdateProfile}
                          required
                          maxLength={120}
                          className="w-full px-3.5 py-2.5 text-sm text-[#141413] bg-white border border-[#E5E5E3] focus:border-[#141413] focus:ring-0 rounded outline-none transition-colors disabled:bg-[#F7F7F5]"
                        />

                      </div>

                      

                      <div className="flex flex-col gap-1.5">

                        <label
                          htmlFor="publication-description"
                          className="text-sm font-medium text-[#141413]"
                        >
                          Tagline & Editorial Mission
                        </label>

                        <textarea
                          id="publication-description"
                          rows={3}
                          value={description}
                          onChange={(event) => {
                            setDescription(event.target.value);
                            setSaveSuccess("");
                          }}
                          disabled={!canUpdateProfile}
                          maxLength={300}
                          placeholder="Independent reporting, essays, and weekly dispatches..."
                          className="w-full px-3.5 py-2.5 text-sm text-[#141413] bg-white border border-[#E5E5E3] focus:border-[#141413] focus:ring-0 rounded outline-none transition-colors resize-y disabled:bg-[#F7F7F5]"
                        />

                      </div>

                    </div>

                  </section>

                  

                  

                  <section className="border-t border-[#E5E5E3] pt-8 flex flex-col gap-6">

                    <div>
                      <h2 className="text-[15px] font-medium text-[#141413]">
                        Appearance & Editorial Typography
                      </h2>
                      <p className="mt-1 text-sm text-[#6E6D68]">
                        Customize the reader's visual identity.
                      </p>
                    </div>

                    

                                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">

                      <div className="flex flex-col gap-2">
                        <label className="text-sm font-medium text-[#141413]">
                          Primary Masthead Ink
                        </label>

                        <div className="flex items-center gap-2">
                          <input
                            type="color"
                            value={
                              /^#[0-9A-Fa-f]{6}$/.test(theme.primary_color)
                                ? theme.primary_color
                                : DEFAULT_THEME.primary_color
                            }
                            disabled={!canUpdateTheme}
                            onChange={(event) => {
                              setTheme((prev) => ({
                                ...prev,
                                primary_color: event.target.value,
                              }));
                              setSaveSuccess("");
                            }}
                            className="w-12 h-11 rounded border border-[#E5E5E3] p-1 bg-white disabled:opacity-50 shrink-0"
                          />
                          <input
                            type="text"
                            value={theme.primary_color}
                            disabled={!canUpdateTheme}
                            maxLength={7}
                            onChange={(event) => {
                              setTheme((prev) => ({
                                ...prev,
                                primary_color: event.target.value,
                              }));
                              setSaveSuccess("");
                            }}
                            className="w-full px-3 py-2.5 rounded border border-[#E5E5E3] font-mono text-sm uppercase outline-none focus:border-[#141413] disabled:bg-[#F7F7F5]"
                          />
                        </div>
                      </div>

                      <div className="flex flex-col gap-2">
                        <label className="text-sm font-medium text-[#141413]">
                          Publication Accent Color
                        </label>

                        <input
                          type="text"
                          value={theme.accent_color}
                          disabled={!canUpdateTheme}
                          maxLength={7}
                          onChange={(event) => {
                            setTheme((prev) => ({
                              ...prev,
                              accent_color: event.target.value,
                            }));
                            setSaveSuccess("");
                          }}
                          className="w-full px-3 py-2.5 rounded border border-[#E5E5E3] font-mono text-sm uppercase outline-none focus:border-[#141413] disabled:bg-[#F7F7F5]"
                        />
                      </div>

                    </div>

                    

                    <div className="flex flex-col gap-3">

                      <span className="text-sm font-medium text-[#141413]">
                        Accent Color Presets
                      </span>

                      <div className="flex flex-wrap gap-3">

                        {ACCENT_PRESETS.map((color) => (
                          <button
                            key={color}
                            type="button"
                            disabled={!canUpdateTheme}
                            onClick={() => {
                              setTheme((prev) => ({
                                ...prev,
                                accent_color: color,
                              }));
                              setSaveSuccess("");
                            }}
                            aria-label={`Select ${color}`}
                            aria-pressed={theme.accent_color === color}
                            style={{ backgroundColor: color }}
                            className={`w-8 h-8 rounded-full border transition hover:scale-110 ${
                              theme.accent_color === color
                                ? "ring-2 ring-offset-2 ring-[#141413]"
                                : "border-black/10"
                            } disabled:opacity-50`}
                          />
                        ))}

                      </div>
                    </div>

                    

                    <div className="flex flex-col gap-3">

                      <span className="text-sm font-medium text-[#141413]">
                        Reader Paper Tone
                      </span>

                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">

                        {SURFACE_TONES.map((tone) => {
                          const selected =
                            theme.surface_tone === tone.id;

                          return (
                            <button
                              key={tone.id}
                              type="button"
                              disabled={!canUpdateTheme}
                              onClick={() => {
                                setTheme((prev) => ({
                                  ...prev,
                                  surface_tone: tone.id,
                                }));
                                setSaveSuccess("");
                              }}
                              className={`flex flex-col gap-3 rounded border p-3 text-left transition ${
                                selected
                                  ? "border-2 border-[#141413]"
                                  : "border-[#E5E5E3] hover:border-[#141413]"
                              } disabled:opacity-50`}
                            >
                              <span
                                style={{ backgroundColor: tone.bg }}
                                className="w-full h-8 rounded border border-black/10"
                              />

                              <span className="text-sm font-medium text-[#141413]">
                                {tone.label}
                              </span>

                              <span className="font-mono text-[11px] text-[#6E6D68]">
                                {tone.bg}
                              </span>
                            </button>
                          );
                        })}

                      </div>
                    </div>

                    

                    <div className="flex flex-col gap-3">

                      <h3 className="text-sm font-medium text-[#141413]">
                        Editorial Font Pairing
                      </h3>

                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">

                        {FONT_PAIRINGS.map((font) => {
                          const selected =
                            theme.font_pairing === font.id;

                          return (
                            <button
                              key={font.id}
                              type="button"
                              disabled={!canUpdateTheme}
                              onClick={() => {
                                setTheme((prev) => ({
                                  ...prev,
                                  font_pairing: font.id,
                                }));
                                setSaveSuccess("");
                              }}
                              className={`flex items-center justify-between gap-3 rounded border p-4 text-left transition ${
                                selected
                                  ? "border-2 border-[#141413] bg-[#F7F7F5]"
                                  : "border-[#E5E5E3] hover:border-[#141413]"
                              } disabled:opacity-50`}
                            >
                              <div>
                                <p className="text-sm font-medium text-[#141413]">
                                  {font.label}
                                </p>

                                <p className="mt-1 text-xs text-[#6E6D68]">
                                  {font.description}
                                </p>
                              </div>

                              <span
                                style={{
                                  fontFamily: font.headingFont,
                                }}
                                className={`${font.specimenClass} text-xl text-[#141413]`}
                              >
                                Aa
                              </span>
                            </button>
                          );
                        })}

                      </div>
                    </div>

                    

                    <div className="flex flex-col gap-3">

                      <h3 className="text-sm font-medium text-[#141413]">
                        Masthead Layout
                      </h3>

                      <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">

                        {HEADER_STYLES.map((style) => {
                          const selected =
                            theme.header_style === style.id;

                          return (
                            <button
                              key={style.id}
                              type="button"
                              disabled={!canUpdateTheme}
                              onClick={() => {
                                setTheme((prev) => ({
                                  ...prev,
                                  header_style: style.id,
                                }));
                                setSaveSuccess("");
                              }}
                              className={`rounded border p-3 text-left transition ${
                                selected
                                  ? "border-2 border-[#141413]"
                                  : "border-[#E5E5E3] hover:border-[#141413]"
                              } disabled:opacity-50`}
                            >
                              <div className="h-12 flex flex-col justify-center gap-1 border-b border-[#E5E5E3] mb-3">

                                <span
                                  className={`h-2 w-12 bg-[#141413] ${
                                    style.id === "centered"
                                      ? "mx-auto"
                                      : ""
                                  }`}
                                />

                                <span
                                  className={`h-1 w-20 bg-[#E5E5E3] ${
                                    style.id === "centered"
                                      ? "mx-auto"
                                      : ""
                                  }`}
                                />

                              </div>

                              <span className="text-xs font-medium text-[#141413]">
                                {style.label}
                              </span>
                            </button>
                          );
                        })}

                      </div>
                    </div>

                  </section>

                  {canUpdateTheme && (
                    <div className="flex flex-col gap-3 border-t border-[#E5E5E3] pt-5 sm:flex-row sm:items-center sm:justify-between">
                      <p className="text-xs text-[#6E6D68]">
                        Restore the theme to its default appearance.
                      </p>

                      <button
                        type="button"
                        onClick={handleResetDefaults}
                        disabled={
                          updateMutation.isPending ||
                          isUploadingLogo
                        }
                        className="w-fit rounded px-3 py-2 text-sm text-[#6E6D68] transition-colors hover:bg-[#F7F7F5] hover:text-[#141413] disabled:cursor-not-allowed disabled:opacity-50"
                      >
                        Reset theme to defaults
                      </button>
                    </div>
                  )}

                  

                  {canDeletePublication && (
                    <section className="border-t border-[#E5E5E3] pt-8">

                      <div className="flex flex-col gap-4 rounded border border-red-200 bg-red-50/40 p-5">

                        <div>
                          <h2 className="text-sm font-medium text-[#B83A2D]">
                            Deactivate Publication
                          </h2>

                          <p className="mt-2 text-sm text-[#6E6D68]">
                            Deactivating hides{" "}
                            {publication?.name || slug} from public
                            readers and archives its newsroom workflows.
                          </p>
                        </div>

                        <div className="flex flex-col gap-1.5">
                          <label
                            htmlFor="deactivate-publication-name"
                            className="text-xs font-medium text-[#57534E]"
                          >
                            Type the publication name to confirm
                          </label>

                          <input
                            id="deactivate-publication-name"
                            type="text"
                            value={deleteConfirmName}
                            onChange={(event) => {
                              setDeleteConfirmName(
                                event.target.value
                              );
                              setDeleteError("");
                            }}
                            placeholder={
                              publication?.name || "qwer"
                            }
                            disabled={deactivateMutation.isPending}
                            autoComplete="off"
                            className="w-full max-w-md rounded border border-red-200 bg-white px-3 py-2 text-sm text-[#141413] outline-none focus:border-[#B83A2D] disabled:bg-[#F7F7F5]"
                          />

                          {deleteError && (
                            <p
                              role="alert"
                              className="text-sm text-[#B83A2D]"
                            >
                              {deleteError}
                            </p>
                          )}
                        </div>

                        <button
                          type="button"
                          onClick={() => {
                            if (
                              deleteConfirmName !==
                              publication?.name
                            ) {
                              return;
                            }

                            setDeleteError("");
                            deactivateMutation.mutate();
                          }}
                          disabled={
                            !publication?.name ||
                            deleteConfirmName !==
                              publication.name ||
                            deactivateMutation.isPending
                          }
                          className="w-fit rounded border border-[#B83A2D] bg-white px-4 py-2 text-sm font-medium text-[#B83A2D] transition-colors hover:bg-[#B83A2D] hover:text-white disabled:cursor-not-allowed disabled:opacity-50"
                        >
                          <span className="inline-flex items-center gap-2">
                            <Trash2 className="w-4 h-4" />
                            Deactivate Publication
                          </span>
                        </button>

                      </div>

                    </section>
                  )}

                </div>

              </form>
            )}

          </main>
      </div>

      {isPreviewOpen && (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-0 sm:p-4"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget) {
              setIsPreviewOpen(false);
            }
          }}
        >
          <section
            role="dialog"
            aria-modal="true"
            aria-labelledby="live-preview-title"
            className="flex h-[100dvh] w-full flex-col overflow-hidden bg-white shadow-xl sm:h-auto sm:max-h-[90vh] sm:max-w-6xl sm:rounded-lg"
          >
            <header className="flex shrink-0 items-center justify-between gap-3 border-b border-[#E5E5E3] px-4 py-3 sm:px-6">
              <div className="min-w-0">
                <h2
                  id="live-preview-title"
                  className="font-medium text-[#141413]"
                >
                  Live Public Blog Preview
                </h2>
                <Link
                  to={`/blog/${encodeURIComponent(slug)}`}
                  className="truncate font-mono text-xs text-[#6E6D68] underline-offset-2 hover:text-[#141413] hover:underline"
                >
                  /blog/{slug}
                </Link>
              </div>

              <div className="flex shrink-0 items-center gap-2">
                <div
                  role="group"
                  aria-label="Preview width"
                  className="hidden items-center rounded border border-[#E5E5E3] p-0.5 sm:flex"
                >
                  <button
                    type="button"
                    aria-pressed={previewWidth === "desktop"}
                    onClick={() => setPreviewWidth("desktop")}
                    className={`inline-flex items-center gap-1.5 rounded px-2 py-1 text-xs transition-colors ${
                      previewWidth === "desktop"
                        ? "bg-[#F0EFEA] text-[#141413]"
                        : "text-[#6E6D68] hover:text-[#141413]"
                    }`}
                  >
                    <Monitor className="h-3.5 w-3.5" />
                    Desktop
                  </button>
                  <button
                    type="button"
                    aria-pressed={previewWidth === "mobile"}
                    onClick={() => setPreviewWidth("mobile")}
                    className={`inline-flex items-center gap-1.5 rounded px-2 py-1 text-xs transition-colors ${
                      previewWidth === "mobile"
                        ? "bg-[#F0EFEA] text-[#141413]"
                        : "text-[#6E6D68] hover:text-[#141413]"
                    }`}
                  >
                    <Smartphone className="h-3.5 w-3.5" />
                    Mobile
                  </button>
                </div>

                <button
                  type="button"
                  onClick={() => setIsPreviewOpen(false)}
                  aria-label="Close live preview"
                  className="rounded p-2 text-[#6E6D68] transition-colors hover:bg-[#F7F7F5] hover:text-[#141413]"
                >
                  <X className="h-5 w-5" />
                </button>
              </div>
            </header>

            <div className="min-h-0 flex-1 overflow-auto bg-[#F0EFEA] p-3 sm:p-6">
              <div
                className={`mx-auto min-h-full overflow-hidden rounded border border-[#E5E5E3] bg-white shadow-sm transition-[max-width] ${
                  previewWidth === "mobile"
                    ? "max-w-[390px]"
                    : "w-full max-w-5xl"
                }`}
              >
                <PublicBlogReader
                  publication={publication}
                  posts={previewPosts}
                  theme={theme}
                  publicationName={name}
                  tagline={description}
                  logoUrl={logoPreviewUrl || logoUrl}
                  preview
                  isLoading={isPreviewPostsLoading}
                  error={isPreviewPostsError}
                />
              </div>
            </div>
          </section>
        </div>
      )}

    </div>
  );
}
