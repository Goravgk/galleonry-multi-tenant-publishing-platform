
import { useEffect, useRef, useState } from "react";

import {
  Building2,
  Check,
  ChevronsUpDown,
  LoaderCircle,
  Plus,
  X,
  AlertCircle,
} from "lucide-react";

import { useActivePublication } from "../context/ActivePublicationContext";

const MAX_SLUG_LENGTH = 50;

const ROLE_BADGE_STYLES = {
  Owner: "bg-stone-100 text-stone-700",
  Editor: "bg-stone-100 text-stone-700",
  Author: "bg-stone-100 text-stone-700",
};


function slugify(text = "") {
  return text
    .toString()
    .toLowerCase()
    .trim()
    .replace(/[^a-z0-9\s-]/g, "")
    .replace(/[\s_-]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, MAX_SLUG_LENGTH)
    .replace(/-+$/, "");
}


export function WorkspaceSwitcher() {
  const {
    publications = [],
    activePublication,
    role,
    isLoading,
    isError,
    error,
    setActivePublication,
    createPublication,
    isCreatingPublication,
  } = useActivePublication();

  const [isOpen, setIsOpen] = useState(false);
  const [isModalOpen, setIsModalOpen] = useState(false);

  const [switchingSlug, setSwitchingSlug] = useState(null);
  const [switchError, setSwitchError] = useState("");

  const dropdownRef = useRef(null);


  useEffect(() => {
    function handleClickOutside(event) {
      if (
        dropdownRef.current &&
        !dropdownRef.current.contains(event.target)
      ) {
        setIsOpen(false);
      }
    }

    function handleKeyDown(event) {
      if (event.key === "Escape") {
        setIsOpen(false);
        setIsModalOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);
    document.addEventListener("keydown", handleKeyDown);

    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
      document.removeEventListener("keydown", handleKeyDown);
    };
  }, []);


  const handleSwitch = async (publication) => {
    if (
      !publication?.slug ||
      publication.slug === activePublication?.slug ||
      switchingSlug
    ) {
      return;
    }

    setSwitchError("");
    setSwitchingSlug(publication.slug);

    try {
      await setActivePublication(publication.slug);
      setIsOpen(false);
    } catch (err) {
      setSwitchError(
        err?.response?.data?.detail ||
        err?.message ||
        "Unable to switch publication."
      );
    } finally {
      setSwitchingSlug(null);
    }
  };


  const openCreateModal = () => {
    setIsOpen(false);
    setIsModalOpen(true);
    setSwitchError("");
  };


  if (isLoading) {
    return (
      <div className="flex items-center gap-3 rounded-md border border-stone-200 bg-white px-3 py-3">
        <LoaderCircle className="h-4 w-4 animate-spin text-stone-600" />

        <span className="font-sans text-sm text-stone-500">
          Loading publications...
        </span>
      </div>
    );
  }


  if (isError) {
    return (
      <div
        role="alert"
        className="flex items-center gap-2 rounded-md border border-red-200 bg-red-50 p-3 text-sm text-red-700"
      >
        <AlertCircle className="h-4 w-4 shrink-0" />

        <span>
          {error?.message || "Unable to load publications."}
        </span>
      </div>
    );
  }


  return (
    <>
      <div className="relative w-full" ref={dropdownRef}>


        <button
          type="button"
          onClick={() => setIsOpen((prev) => !prev)}
          aria-expanded={isOpen}
          aria-haspopup="listbox"
          className="flex min-h-11 w-full items-center justify-between gap-2 rounded-md border border-stone-200 bg-white px-3 py-2 text-left transition-colors duration-150 hover:border-stone-400 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-stone-900/10"
        >
          <div className="flex min-w-0 items-center gap-2">

            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-sm bg-[#18181B] font-serif text-sm text-white">
              {activePublication?.name?.charAt(0)?.toUpperCase() || (
                <Building2 className="h-3.5 w-3.5" />
              )}
            </span>

            <div className="flex min-w-0 items-center gap-2">
              <span className="truncate text-sm font-medium text-[#18181B]">
                {activePublication?.name || "Select Publication"}
              </span>

              {role && (
                <span className="shrink-0 font-mono text-[10px] uppercase tracking-wide text-stone-500">
                  {role}
                </span>
              )}
            </div>
          </div>

          <ChevronsUpDown className="h-4 w-4 shrink-0 text-stone-500" />
        </button>


        {isOpen && (
          <div className="absolute left-0 right-0 z-40 mt-1.5 overflow-hidden rounded-lg border border-stone-200 bg-white shadow-[0_8px_20px_-6px_rgba(0,0,0,0.10)]">

            <div className="px-3 py-2.5">
              <span className="font-mono text-[10px] font-medium uppercase tracking-[0.08em] text-stone-500">
                Publications ({publications.length})
              </span>
            </div>


            <div
              role="listbox"
              aria-label="Available publications"
              className="max-h-64 overflow-y-auto"
            >
              {publications.length === 0 ? (
                <div className="px-3 py-5 text-center">
                  <Building2 className="mx-auto mb-2 h-6 w-6 text-stone-300" />

                  <p className="text-sm text-stone-600">
                    No publications yet.
                  </p>

                  <p className="mt-1 text-xs text-stone-400">
                    Create your first publication.
                  </p>
                </div>
              ) : (
                publications.map((publication) => {
                  const isActive =
                    publication.slug === activePublication?.slug;

                  const isSwitching =
                    switchingSlug === publication.slug;

                  const publicationRole =
                    publication.role ||
                    publication.membership_role ||
                    publication.current_user_role ||
                    "Member";

                  return (
                    <button
                      key={publication.id || publication.slug}
                      type="button"
                      role="option"
                      aria-selected={isActive}
                      disabled={Boolean(switchingSlug)}
                      onClick={() => handleSwitch(publication)}
                      className={`flex w-full items-center justify-between gap-3 px-3 py-2.5 text-left transition-colors disabled:opacity-50 ${
                        isActive
                          ? "bg-[#F6F5F2]"
                          : "hover:bg-stone-50"
                      }`}
                    >
                      <div className="flex min-w-0 items-center gap-2.5">

                        <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-sm bg-stone-100">
                          <Building2 className="h-3.5 w-3.5 text-stone-500" />
                        </span>

                        <div className="min-w-0">
                          <p className="truncate text-sm font-medium text-[#18181B]">
                            {publication.name}
                          </p>

                          <p className="truncate font-mono text-[10px] text-stone-500">
                            /blog/{publication.slug} · {publicationRole}
                          </p>
                        </div>
                      </div>

                      {isSwitching ? (
                        <LoaderCircle className="h-4 w-4 animate-spin text-stone-700" />
                      ) : isActive ? (
                        <Check className="h-4 w-4 shrink-0 text-[#18181B]" />
                      ) : null}
                    </button>
                  );
                })
              )}
            </div>


            <div className="border-t border-stone-200 p-1.5">
              <button
                type="button"
                onClick={openCreateModal}
                className="flex w-full items-center gap-2 rounded-sm px-3 py-2.5 text-left text-sm font-medium text-[#18181B] transition-colors hover:bg-stone-100"
              >
                <Plus className="h-4 w-4" />
                Create new publication
              </button>
            </div>


            {switchError && (
              <div
                role="alert"
                className="border-t border-red-100 bg-red-50 p-3 text-xs text-red-700"
              >
                {switchError}
              </div>
            )}
          </div>
        )}
      </div>


      {isModalOpen && (
        <CreatePublicationModal
          onClose={() => setIsModalOpen(false)}
          onCreate={createPublication}
          isSubmitting={isCreatingPublication}
        />
      )}
    </>
  );
}


export function CreatePublicationModal({
  onClose,
  onCreate,
  isSubmitting = false,
}) {
  const [name, setName] = useState("");
  const [slug, setSlug] = useState("");
  const [slugTouched, setSlugTouched] = useState(false);
  const [isEditingSlug, setIsEditingSlug] = useState(false);

  const [description, setDescription] = useState("");
  const [errorMessage, setErrorMessage] = useState("");


  const handleNameChange = (event) => {
    const value = event.target.value;

    setName(value);

    if (!slugTouched) {
      setSlug(slugify(value));
    }
  };


  const handleSlugChange = (event) => {
    setSlugTouched(true);
    setSlug(slugify(event.target.value));
  };


  const handleSubmit = async (event) => {
    event.preventDefault();
    setErrorMessage("");

    const trimmedName = name.trim();
    const trimmedSlug = slug.trim();
    const trimmedDescription = description.trim();

    if (!trimmedName) {
      setErrorMessage("Publication name is required.");
      return;
    }

    if (!trimmedSlug) {
      setErrorMessage("Publication URL slug is required.");
      return;
    }

    if (trimmedSlug.length > MAX_SLUG_LENGTH) {
      setErrorMessage(
        `Publication URL slug cannot exceed ${MAX_SLUG_LENGTH} characters.`
      );
      return;
    }

    if (typeof onCreate !== "function") {
      setErrorMessage("Publication creation is unavailable.");
      return;
    }

    try {
      await onCreate({
        name: trimmedName,
        slug: trimmedSlug,
        description: trimmedDescription,
      });

      onClose();
    } catch (error) {
      const apiError = error?.response?.data;

      const firstError =
        apiError?.detail ||
        apiError?.slug?.[0] ||
        apiError?.name?.[0] ||
        apiError?.description?.[0] ||
        error?.message ||
        "Failed to create publication. Please try again.";

      setErrorMessage(
        typeof firstError === "string"
          ? firstError
          : "Failed to create publication. Please try again."
      );
    }
  };


  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-[#18181B]/35 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="create-publication-title"
      onMouseDown={(event) => {
        if (
          event.target === event.currentTarget &&
          !isSubmitting
        ) {
          onClose();
        }
      }}
    >
      <div className="w-full max-w-[440px] rounded-xl border border-stone-200 bg-white p-6 shadow-[0_16px_48px_-12px_rgba(0,0,0,0.18)]">


        <div className="mb-5 flex items-center justify-between gap-4">

          <h2
            id="create-publication-title"
            className="font-display text-2xl font-normal tracking-tight text-[#18181B]"
          >
            Create a publication
          </h2>

          <button
            type="button"
            onClick={onClose}
            disabled={isSubmitting}
            aria-label="Close dialog"
            className="rounded-md p-1.5 text-stone-500 transition-colors hover:bg-stone-100 hover:text-[#18181B] disabled:opacity-50"
          >
            <X className="h-4 w-4" />
          </button>
        </div>


        <form
          onSubmit={handleSubmit}
          className="flex flex-col gap-5"
        >


          {errorMessage && (
            <div
              role="alert"
              className="flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-700"
            >
              <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
              <span>{errorMessage}</span>
            </div>
          )}


          <div className="flex flex-col gap-2">

            <label
              htmlFor="publication-name"
              className="text-sm font-medium text-[#18181B]"
            >
              Publication name
            </label>

            <input
              id="publication-name"
              type="text"
              required
              maxLength={150}
              autoFocus
              value={name}
              onChange={handleNameChange}
              placeholder=""
              disabled={isSubmitting}
              className="w-full rounded-md border border-stone-300 bg-white px-3 py-2.5 text-sm text-[#18181B] outline-none transition-all duration-150 focus:border-[#18181B] focus:shadow-[0_0_0_3px_rgba(24,24,27,0.08)] disabled:bg-stone-50"
            />


            <div className="flex min-h-5 w-full items-center gap-2 font-mono text-xs text-[#71717A]">

              {isEditingSlug ? (
                <>
                  <input
                    type="text"
                    aria-label="Publication URL slug"
                    value={slug}
                    onChange={handleSlugChange}
                    maxLength={MAX_SLUG_LENGTH}
                    placeholder="publication-slug"
                    disabled={isSubmitting}
                    className="min-w-0 flex-1 border-b border-[#18181B] bg-transparent py-0.5 font-mono text-xs text-[#18181B] outline-none"
                  />

                  <button
                    type="button"
                    onClick={() => setIsEditingSlug(false)}
                    disabled={isSubmitting}
                    className="ml-auto shrink-0 font-sans text-xs text-[#71717A] underline underline-offset-2 transition-colors hover:text-[#18181B]"
                  >
                    Done
                  </button>
                </>
              ) : (
                <>
                  <span className="min-w-0 flex-1 truncate">
                    {slug}
                  </span>

                  <button
                    type="button"
                    onClick={() => setIsEditingSlug(true)}
                    disabled={isSubmitting}
                    className="ml-auto shrink-0 font-sans text-xs text-[#71717A] underline underline-offset-2 transition-colors hover:text-[#18181B]"
                  >
                    Edit
                  </button>
                </>
              )}

            </div>
          </div>


          <div className="flex flex-col gap-2">

            <label
              htmlFor="publication-description"
              className="text-sm font-medium text-[#18181B]"
            >
              Short description
              <span className="ml-1 font-normal text-stone-400">
                (optional)
              </span>
            </label>

            <textarea
              id="publication-description"
              rows={3}
              maxLength={500}
              value={description}
              onChange={(event) =>
                setDescription(event.target.value)
              }
              placeholder=""
              disabled={isSubmitting}
              className="w-full resize-none rounded-md border border-stone-300 bg-white px-3 py-2.5 text-sm leading-6 text-[#18181B] outline-none transition-all duration-150 focus:border-[#18181B] focus:shadow-[0_0_0_3px_rgba(24,24,27,0.08)] disabled:bg-stone-50"
            />

            <p className="text-right font-mono text-[10px] text-stone-400">
              {description.length}/500
            </p>
          </div>


          <div className="flex items-center justify-end gap-2 pt-1">

            <button
              type="button"
              onClick={onClose}
              disabled={isSubmitting}
              className="rounded-md border border-stone-300 bg-white px-4 py-2.5 text-sm font-medium text-stone-700 transition-colors hover:border-[#18181B] hover:text-[#18181B] disabled:opacity-50"
            >
              Cancel
            </button>

            <button
              type="submit"
              disabled={
                isSubmitting ||
                !name.trim() ||
                !slug.trim()
              }
              className="inline-flex items-center justify-center gap-2 rounded-md bg-[#18181B] px-4 py-2.5 text-sm font-medium text-white transition-colors hover:bg-[#333330] focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#18181B]/20 disabled:cursor-not-allowed disabled:opacity-50"
            >
              {isSubmitting ? (
                <>
                  <LoaderCircle className="h-4 w-4 animate-spin" />
                  Creating...
                </>
              ) : (
                <>Create publication</>
              )}
            </button>

          </div>
        </form>
      </div>
    </div>
  );
}


export default WorkspaceSwitcher;
