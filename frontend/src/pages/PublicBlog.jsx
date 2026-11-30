import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import {
  getPublicPost,
  getPublicPublication,
  listPublicPosts,
} from "../api/publicBlog";
import {
  PublicBlogArticle,
  PublicBlogReader,
} from "../components/PublicBlog";

function PublicLoadingState() {
  return (
    <main
      className="flex min-h-screen items-center justify-center bg-[#F7F7F5] text-sm text-[#6E6D68]"
      role="status"
    >
      Loading publication...
    </main>
  );
}

function PublicErrorState() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-3 bg-[#F7F7F5] px-6 text-center">
      <h1 className="font-serif text-2xl text-[#141413]">
        Publication unavailable
      </h1>
      <p className="text-sm text-[#6E6D68]">
        This publication or story could not be found.
      </p>
    </main>
  );
}

export default function PublicBlogPage() {
  const { slug, postSlug } = useParams();

  const publicationQuery = useQuery({
    queryKey: ["public-publication", slug],
    queryFn: () => getPublicPublication(slug),
    enabled: Boolean(slug),
    staleTime: 5 * 60 * 1000,
  });

  const postsQuery = useQuery({
    queryKey: ["public-posts", slug, 3],
    queryFn: () => listPublicPosts(slug, { page_size: 3 }),
    enabled: Boolean(slug && !postSlug),
    staleTime: 60 * 1000,
  });

  const postQuery = useQuery({
    queryKey: ["public-post", slug, postSlug],
    queryFn: () => getPublicPost(slug, postSlug),
    enabled: Boolean(slug && postSlug),
    staleTime: 5 * 60 * 1000,
  });

  if (publicationQuery.isLoading) {
    return <PublicLoadingState />;
  }

  if (publicationQuery.isError || !publicationQuery.data) {
    return <PublicErrorState />;
  }

  if (postSlug) {
    if (postQuery.isLoading) {
      return <PublicLoadingState />;
    }

    if (postQuery.isError || !postQuery.data) {
      return <PublicErrorState />;
    }

    return (
      <PublicBlogArticle
        publication={publicationQuery.data}
        post={postQuery.data}
      />
    );
  }

  const postsResponse = postsQuery.data;
  const posts = Array.isArray(postsResponse)
    ? postsResponse.slice(0, 3)
    : (postsResponse?.results || []).slice(0, 3);

  return (
    <PublicBlogReader
      publication={publicationQuery.data}
      posts={posts}
      isLoading={postsQuery.isLoading}
      error={postsQuery.error}
    />
  );
}
