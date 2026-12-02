
import { useState, useEffect } from 'react';
import { Link, useOutletContext, useParams } from 'react-router';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowLeft,
  Flag,
  Tag,
} from 'lucide-react';

import { fetchPublicPostDetail } from '../../api/publicApi';
import ReportPostModal from '../../components/ReportPostModal';
import {
  formatPublishedDate,
  getAuthorDisplay,
  getCategoryName,
  getReadTime,
} from '../../utils/publicEditorial';

export default function PublicPostDetail() {
  const { slug, postSlug } = useParams();
  const outletContext = useOutletContext();
  const publication = outletContext?.publication;

  const [isReportOpen, setIsReportOpen] = useState(false);

  const {
    data: post,
    isLoading,
    isError,
  } = useQuery({
    queryKey: ['public-post-detail', slug, postSlug],
    queryFn: () => fetchPublicPostDetail(slug, postSlug),
    enabled: Boolean(slug && postSlug),
    retry: false,
  });

  useEffect(() => {
    if (post?.title) {
      document.title = publication?.name
        ? `${post.title} | ${publication.name}`
        : post.title;
    }

    return () => {
      document.title = publication?.name || 'Blog';
    };
  }, [post?.title, publication?.name]);

  if (isLoading) {
    return (
      <div className="mx-auto max-w-3xl animate-pulse space-y-6 px-5 py-10 sm:px-8">
        <div className="h-3 w-24 bg-[#E5E2DC]" />
        <div className="space-y-3">
          <div className="h-10 w-3/4 bg-[#E5E2DC]" />
          <div className="h-10 w-1/2 bg-[#E5E2DC]" />
        </div>
        <div className="h-4 w-1/3 bg-[#E5E2DC]" />
        <div className="h-64 w-full bg-[#E5E2DC]" />
        <div className="space-y-3">
          <div className="h-4 w-full bg-[#E5E2DC]" />
          <div className="h-4 w-full bg-[#E5E2DC]" />
          <div className="h-4 w-5/6 bg-[#E5E2DC]" />
        </div>
      </div>
    );
  }

  if (isError || !post) {
    return (
      <div className="mx-auto max-w-3xl space-y-4 px-5 py-16 text-center sm:px-8">
        <h1
          className="text-3xl text-[#1A1A1A]"
          style={{ fontFamily: 'var(--pub-font-heading)' }}
        >
          Article Not Found
        </h1>

        <p className="text-sm text-[#6B6860]">
          This article may be unpublished, scheduled for later, or removed.
        </p>

        <Link
          to={`/blog/${slug}`}
          className="inline-flex items-center gap-2 text-sm font-medium text-[#1A1A1A] underline underline-offset-2"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to {publication?.name || 'publication'}
        </Link>
      </div>
    );
  }

  const coverImage = post.cover_image_url || post.cover_image;

  const publishedDate = post.published_at
    ? new Date(post.published_at)
    : null;

  const hasValidDate =
    publishedDate && !Number.isNaN(publishedDate.getTime());
  const author = getAuthorDisplay(post);
  const categoryName = getCategoryName(post);
  const formattedDate = hasValidDate
    ? formatPublishedDate(post.published_at, { month: 'long' })
    : '';
  const metadata = [
    author && `BY ${author}`,
    formattedDate,
    getReadTime(post),
  ]
    .filter(Boolean)
    .join(' · ');

  return (
    <article className="mx-auto max-w-3xl px-5 py-9 sm:px-8 sm:py-12">
      <Link
        to={`/blog/${slug}`}
        className="mb-8 inline-flex items-center gap-1.5 text-xs text-[#6B6860] transition hover:text-[#1A1A1A]"
      >
        <ArrowLeft className="h-3.5 w-3.5" />
        Back to dispatches
      </Link>

      <header className="border-b border-[#E5E2DC] pb-7">
        {categoryName &&
          (post.category?.slug ? (
            <Link
              to={`/blog/${slug}?category=${encodeURIComponent(
                post.category.slug
              )}`}
              className="mb-3 inline-block text-xs font-semibold uppercase tracking-widest text-[#B91C1C] hover:underline"
            >
              {categoryName}
            </Link>
          ) : (
            <p className="mb-3 text-xs font-semibold uppercase tracking-widest text-[#B91C1C]">
              {categoryName}
            </p>
          ))}

        <h1
          className="break-words [overflow-wrap:anywhere] text-4xl font-medium leading-[1.05] tracking-tight text-[#1A1A1A] sm:text-5xl"
          style={{ fontFamily: 'var(--pub-font-heading)' }}
        >
          {post.title}
        </h1>

        {post.excerpt && (
          <p className="mt-4 max-w-2xl text-lg leading-7 text-[#6B6860]">
            {post.excerpt}
          </p>
        )}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4">
          <div className="text-xs uppercase tracking-wider text-[#6B6860]">
            {formattedDate ? (
              <>
                {author && `BY ${author} · `}
                <time dateTime={post.published_at}>{formattedDate}</time>
                {' · '}
                {getReadTime(post)}
              </>
            ) : (
              metadata
            )}
          </div>

          <button
            type="button"
            onClick={() => setIsReportOpen(true)}
            className="inline-flex items-center gap-1.5 text-xs text-[#6B6860] transition hover:text-[#1A1A1A]"
          >
            <Flag className="h-3 w-3" />
            <span>Report</span>
          </button>
        </div>
      </header>

      {coverImage && (
        <figure className="my-8 aspect-[16/9] w-full overflow-hidden border border-[#E5E2DC]">
          <img
            src={coverImage}
            alt={post.title || 'Article cover'}
            className="h-full w-full object-cover"
          />
        </figure>
      )}

      <div
        className="
          prose mx-auto max-w-[65ch] py-8 text-[18px] leading-[1.75] text-[#1A1A1A]
          [&_h1]:mb-4 [&_h1]:mt-8 [&_h1]:text-3xl [&_h1]:font-bold
          [&_h2]:mb-4 [&_h2]:mt-10 [&_h2]:text-2xl [&_h2]:font-semibold [&_h2]:text-[#1A1A1A] [&_h2]:[font-family:var(--pub-font-heading)]
          [&_h3]:mb-3 [&_h3]:mt-8 [&_h3]:text-xl [&_h3]:font-semibold [&_h3]:text-[#1A1A1A] [&_h3]:[font-family:var(--pub-font-heading)]
          [&_p]:mb-6
          [&_a]:text-[#B91C1C] [&_a]:underline [&_a]:decoration-[#B91C1C] [&_a]:underline-offset-2
          [&_blockquote]:my-8 [&_blockquote]:border-l-2 [&_blockquote]:border-[#E5E2DC] [&_blockquote]:pl-5 [&_blockquote]:text-[#6B6860] [&_blockquote]:italic
          [&_blockquote_p]:mb-0
          [&_img]:my-8 [&_img]:h-auto [&_img]:max-w-full
          [&_ul]:mb-6 [&_ul]:list-disc [&_ul]:pl-6
          [&_ol]:mb-6 [&_ol]:list-decimal [&_ol]:pl-6
          [&_pre]:my-6 [&_pre]:overflow-x-auto [&_pre]:border [&_pre]:border-[#E5E2DC] [&_pre]:p-4
          [&_code]:bg-[#F3F1EC] [&_code]:px-1 [&_code]:py-0.5
        "
        style={{ fontFamily: 'var(--pub-font-body)' }}
        dangerouslySetInnerHTML={{
          __html: post.content_html || '',
        }}
      />

      {post.tags?.length > 0 && (
        <footer className="mt-8 flex flex-wrap items-center gap-x-4 gap-y-2">
          {post.tags.map((tag) => {
            const tagName = tag.name || tag;
            const tagSlug = tag.slug;

            return (
              <Link
                key={tag.id || tag.slug || tagName}
                to={
                  tagSlug
                    ? `/blog/${slug}?tag=${encodeURIComponent(tagSlug)}`
                    : `/blog/${slug}`
                }
                className="inline-flex items-center gap-1 text-xs text-[#6B6860] transition hover:text-[#1A1A1A]"
              >
                <Tag className="h-3 w-3" />
                {tagName}
              </Link>
            );
          })}
        </footer>
      )}

      <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-[#E5E2DC] pt-5">
        <Link
          to={`/blog/${slug}`}
          className="inline-flex items-center gap-1.5 text-xs text-[#6B6860] transition hover:text-[#1A1A1A]"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to dispatches
        </Link>
        <a
          href="#subscribe"
          className="text-xs text-[#6B6860] transition hover:text-[#1A1A1A]"
        >
          Subscribe to {publication?.name || 'publication'}
        </a>
      </div>

      <ReportPostModal
        slug={slug}
        postSlug={postSlug}
        postTitle={post.title}
        isOpen={isReportOpen}
        onClose={() => setIsReportOpen(false)}
      />
    </article>
  );
}
