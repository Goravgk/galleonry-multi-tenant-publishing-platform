
import { useCallback, useEffect, useRef, useState } from "react";
import { useEditor, EditorContent } from "@tiptap/react";

import StarterKit from "@tiptap/starter-kit";
import Image from "@tiptap/extension-image";
import Link from "@tiptap/extension-link";
import Placeholder from "@tiptap/extension-placeholder";

import { uploadImageToCloudinary } from "../utils/cloudinaryUpload";

const DEFAULT_CONTENT = {
  type: "doc",
  content: [{ type: "paragraph" }],
};

function ToolbarButton({
  children,
  title,
  active = false,
  disabled = false,
  onClick,
}) {
  return (
    <button
      type="button"
      title={title}
      aria-label={title}
      aria-pressed={active}
      disabled={disabled}
      onClick={onClick}
      className={`rounded-md px-2.5 py-1.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-40 ${
        active
          ? "bg-indigo-600 text-white"
          : "text-slate-700 hover:bg-slate-200"
      }`}
    >
      {children}
    </button>
  );
}

export default function TiptapEditor({
  initialContent = null,
  value,
  initialHTML,
  onChange,
  onStatsChange,
  headerSlot = null,
  toolbarAfterSlot = null,
  editable = true,
  disabled = false,
  placeholder = "Content",
}) {
  const fileInputRef = useRef(null);
  const lastExternalContentRef = useRef(null);

  const [isUploading, setIsUploading] = useState(false);
  const [editorError, setEditorError] = useState("");
  const [linkInput, setLinkInput] = useState("");
  const [showLinkInput, setShowLinkInput] = useState(false);

  const isEditable = editable && !disabled;

  const initialEditorContent =
    initialContent ?? value ?? initialHTML ?? DEFAULT_CONTENT;

  const emitWordCount = useCallback((currentEditor) => {
    if (!currentEditor || currentEditor.isDestroyed) return;

    const text = currentEditor.getText().trim();
    onStatsChange?.({
      words: text ? text.split(/\s+/).length : 0,
    });
  }, [onStatsChange]);

  const editor = useEditor({
    extensions: [
      StarterKit.configure({
        heading: {
          levels: [2, 3],
        },
        link: false,
      }),


      Image.configure({
        inline: false,
        allowBase64: false,
        HTMLAttributes: {
          class: "rounded-xl max-w-full h-auto my-6",
          loading: "lazy",
        },
      }),

      Link.configure({
        openOnClick: false,
        autolink: true,
        linkOnPaste: true,
        HTMLAttributes: {
          target: "_blank",
          rel: "noopener noreferrer nofollow",
          class: "text-indigo-600 underline hover:text-indigo-800",
        },
      }),

      Placeholder.configure({
        placeholder,
      }),
    ],

    content: initialEditorContent,
    editable: isEditable,

    onUpdate: ({ editor: currentEditor }) => {
      onChange?.({
        content_json: currentEditor.getJSON(),
        content_html: currentEditor.getHTML(),
      });
      emitWordCount(currentEditor);
    },
  });

  useEffect(() => {
    emitWordCount(editor);
  }, [editor, emitWordCount]);

  const syncExternalContent = useCallback(() => {
    if (!editor || editor.isDestroyed || value == null) return;

    const incomingContent =
      typeof value === "string"
        ? value
        : JSON.stringify(value);

    const currentContent =
      typeof value === "string"
        ? editor.getHTML()
        : JSON.stringify(editor.getJSON());

    if (currentContent === incomingContent) {
      lastExternalContentRef.current = incomingContent;
      return;
    }

    if (editor.isFocused) return;

    if (lastExternalContentRef.current === incomingContent) {
      return;
    }

    editor.commands.setContent(value, { emitUpdate: false });
    emitWordCount(editor);

    lastExternalContentRef.current = incomingContent;
  }, [editor, emitWordCount, value]);

  useEffect(() => {
    syncExternalContent();
  }, [syncExternalContent]);

  useEffect(() => {
    if (!editor || editor.isDestroyed) return;

    const handleBlur = () => {
      Promise.resolve().then(() => {
        syncExternalContent();
      });
    };

    editor.on("blur", handleBlur);

    return () => {
      editor.off("blur", handleBlur);
    };
  }, [editor, syncExternalContent]);

  useEffect(() => {
    if (!editor || editor.isDestroyed) return;

    editor.setEditable(isEditable);
  }, [editor, isEditable]);

  const handleSetLink = useCallback(() => {
    if (!editor || editor.isDestroyed) return;

    const rawUrl = linkInput.trim();

    if (!rawUrl) {
      editor
        .chain()
        .focus()
        .extendMarkRange("link")
        .unsetLink()
        .run();

      setShowLinkInput(false);
      setLinkInput("");
      setEditorError("");
      return;
    }

    let parsedUrl;

    try {
      const normalizedUrl =
        /^[a-z][a-z\d+.-]*:/i.test(rawUrl)
          ? rawUrl
          : `https://${rawUrl}`;

      parsedUrl = new URL(normalizedUrl);
    } catch {
      setEditorError("Please enter a valid URL.");
      return;
    }

    const isHttp =
      parsedUrl.protocol === "http:" ||
      parsedUrl.protocol === "https:";

    const isMailto =
      parsedUrl.protocol === "mailto:" &&
      /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(parsedUrl.pathname);

    if (
      (!isHttp && !isMailto) ||
      parsedUrl.username ||
      parsedUrl.password
    ) {
      setEditorError("This URL is not allowed.");
      return;
    }

    editor
      .chain()
      .focus()
      .extendMarkRange("link")
      .setLink({
        href: parsedUrl.href,
        target: isHttp ? "_blank" : null,
        rel: isHttp
          ? "noopener noreferrer nofollow"
          : null,
      })
      .run();

    setShowLinkInput(false);
    setLinkInput("");
    setEditorError("");
  }, [editor, linkInput]);

  const handleImageButton = () => {
    if (!isEditable || isUploading) return;

    fileInputRef.current?.click();
  };

  const handleImageUpload = async (event) => {
    const file = event.target.files?.[0];

    event.target.value = "";

    if (!file || !editor || editor.isDestroyed) return;

    setIsUploading(true);
    setEditorError("");

    try {
      const image = await uploadImageToCloudinary(file);

      if (editor.isDestroyed || !editor.isEditable) {
        return;
      }

      editor
        .chain()
        .focus()
        .setImage({
          src: image.secure_url,
          alt: file.name.replace(/\.[^/.]+$/, ""),
          title: file.name,
        })
        .run();
    } catch (error) {
      setEditorError(
        error.message || "Image upload failed."
      );
    } finally {
      setIsUploading(false);
    }
  };

  if (!editor) {
    return (
      <div className="flex min-h-[400px] items-center justify-center rounded-xl border border-slate-200 bg-slate-50">
        <span className="text-sm text-slate-500">
          Loading editor...
        </span>
      </div>
    );
  }

  const toolbar = (label, title, active, action) => (
    <ToolbarButton
      title={title}
      active={active}
      disabled={!isEditable}
      onClick={action}
    >
      {label}
    </ToolbarButton>
  );

  return (
    <div className="flex min-h-full flex-col bg-white">

      <div className="sticky top-0 z-10 flex flex-wrap items-center justify-center gap-1 border-b border-neutral-200 bg-white/95 px-3 py-2.5 backdrop-blur sm:px-4">

        {toolbar(
          <strong>B</strong>,
          "Bold",
          editor.isActive("bold"),
          () => editor.chain().focus().toggleBold().run()
        )}

        {toolbar(
          <em>I</em>,
          "Italic",
          editor.isActive("italic"),
          () => editor.chain().focus().toggleItalic().run()
        )}

        {toolbar(
          <s>S</s>,
          "Strikethrough",
          editor.isActive("strike"),
          () => editor.chain().focus().toggleStrike().run()
        )}

        <span className="mx-1 h-6 w-px bg-slate-300" />

        {toolbar(
          "H2",
          "Heading 2",
          editor.isActive("heading", { level: 2 }),
          () => editor.chain().focus().toggleHeading({ level: 2 }).run()
        )}

        {toolbar(
          "H3",
          "Heading 3",
          editor.isActive("heading", { level: 3 }),
          () => editor.chain().focus().toggleHeading({ level: 3 }).run()
        )}

        <span className="mx-1 h-6 w-px bg-slate-300" />

        {toolbar(
          "• List",
          "Bullet List",
          editor.isActive("bulletList"),
          () => editor.chain().focus().toggleBulletList().run()
        )}

        {toolbar(
          "1. List",
          "Ordered List",
          editor.isActive("orderedList"),
          () => editor.chain().focus().toggleOrderedList().run()
        )}

        {toolbar(
          "Quote",
          "Blockquote",
          editor.isActive("blockquote"),
          () => editor.chain().focus().toggleBlockquote().run()
        )}

        {toolbar(
          "</>",
          "Code Block",
          editor.isActive("codeBlock"),
          () => editor.chain().focus().toggleCodeBlock().run()
        )}

        <span className="mx-1 h-6 w-px bg-slate-300" />

        <ToolbarButton
          title="Insert Link"
          active={editor.isActive("link")}
          disabled={!isEditable}
          onClick={() => {
            setEditorError("");
            setLinkInput(
              editor.getAttributes("link").href || ""
            );
            setShowLinkInput((previous) => !previous);
          }}
        >
          Link
        </ToolbarButton>

        <ToolbarButton
          title="Upload Image"
          disabled={!isEditable || isUploading}
          onClick={handleImageButton}
        >
          {isUploading ? "Uploading..." : "Image"}
        </ToolbarButton>

        <input
          ref={fileInputRef}
          type="file"
          accept="image/jpeg,image/png,image/webp,image/gif"
          className="hidden"
          onChange={handleImageUpload}
        />

        <span className="mx-1 h-6 w-px bg-slate-300" />

        <div className="ml-auto flex items-center gap-1">
          <ToolbarButton
            title="Undo"
            disabled={!isEditable || !editor.can().undo()}
            onClick={() => editor.chain().focus().undo().run()}
          >
            Undo
          </ToolbarButton>

          <ToolbarButton
            title="Redo"
            disabled={!isEditable || !editor.can().redo()}
            onClick={() => editor.chain().focus().redo().run()}
          >
            Redo
          </ToolbarButton>
        </div>
      </div>

      {toolbarAfterSlot}

      {showLinkInput && isEditable && (
        <div className="flex flex-wrap items-center gap-2 border-b border-slate-200 bg-slate-50 p-3">
          <input
            type="text"
            value={linkInput}
            onChange={(event) => setLinkInput(event.target.value)}
            onKeyDown={(event) => {
              if (event.key === "Enter") {
                event.preventDefault();
                handleSetLink();
              }
            }}
            placeholder="https://example.com"
            className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500"
          />

          <button
            type="button"
            onClick={handleSetLink}
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-700"
          >
            Apply
          </button>

          <button
            type="button"
            onClick={() => {
              setShowLinkInput(false);
              setLinkInput("");
            }}
            className="rounded-lg border border-slate-300 px-4 py-2 text-sm"
          >
            Cancel
          </button>
        </div>
      )}

      {editorError && (
        <div
          role="alert"
          className="border-b border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700"
        >
          {editorError}
        </div>
      )}

      <div className="mx-auto w-full max-w-2xl px-6 pt-12 pb-24">
        {headerSlot}
        <EditorContent
          editor={editor}
          className="prose prose-lg prose-stone max-w-none min-h-[500px] focus-within:outline-none prose-headings:font-serif prose-blockquote:border-l-2 prose-blockquote:border-stone-800 prose-blockquote:not-italic prose-blockquote:text-stone-700"
        />

        {isUploading && (
          <div className="mt-4 rounded-md bg-indigo-50 px-4 py-3 text-sm text-indigo-700">
            Uploading image to Cloudinary...
          </div>
        )}

      </div>
    </div>
  );
}
