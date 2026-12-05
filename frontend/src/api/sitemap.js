
const SITE_URL = (
  process.env.SITE_URL || "https://galleonry.vercel.app"
).replace(/\/+$/, "");

const BACKEND_API_URL = (
  process.env.BACKEND_API_URL || ""
).replace(/\/+$/, "");

function escapeXml(value) {
  return String(value).replace(/[<>&'"]/g, (char) => ({
    "<": "&lt;",
    ">": "&gt;",
    "&": "&amp;",
    "'": "&apos;",
    '"': "&quot;",
  })[char]);
}

function formatDate(value) {
  if (!value) return "";

  const date = new Date(value);

  if (Number.isNaN(date.getTime())) return "";

  return `\n    <lastmod>${date.toISOString()}</lastmod>`;
}

export default async function handler(req, res) {
  if (req.method !== "GET") {
    res.setHeader("Allow", "GET");
    return res.status(405).send("Method not allowed");
  }

  if (!BACKEND_API_URL) {
    return res.status(500).send(
      "BACKEND_API_URL is not configured"
    );
  }

  try {
    const response = await fetch(
      `${BACKEND_API_URL}/api/public/sitemap/`,
      {
        method: "GET",
        headers: {
          Accept: "application/json",
        },
        signal: AbortSignal.timeout(10000),
      }
    );

    if (!response.ok) {
      throw new Error(
        `Django API returned ${response.status}`
      );
    }

    const data = await response.json();

    // Supports both normal arrays and DRF pagination.
    const posts = Array.isArray(data)
      ? data
      : Array.isArray(data.results)
        ? data.results
        : null;

    if (!posts) {
      throw new Error("Invalid sitemap API response");
    }

    const urls = [];

    // Landing page
    urls.push(`
  <url>
    <loc>${escapeXml(SITE_URL)}/</loc>
  </url>`);

    // Publication homepages (unique publication slugs)
    const publicationSlugs = [
      ...new Set(
        posts
          .map((post) => post.publication_slug)
          .filter(Boolean)
      ),
    ];

    for (const slug of publicationSlugs) {
      const publicationUrl =
        `${SITE_URL}/blog/${encodeURIComponent(slug)}`;

      urls.push(`
  <url>
    <loc>${escapeXml(publicationUrl)}</loc>
  </url>`);
    }

    // Published article URLs
    for (const post of posts) {
      if (!post.publication_slug || !post.slug) {
        continue;
      }

      const articleUrl =
        `${SITE_URL}/blog/` +
        `${encodeURIComponent(post.publication_slug)}/` +
        `${encodeURIComponent(post.slug)}`;

      urls.push(`
  <url>
    <loc>${escapeXml(articleUrl)}</loc>${formatDate(
        post.updated_at || post.published_at
      )}
  </url>`);
    }

    const xml = `<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
${urls.join("\n")}
</urlset>`;

    res.setHeader(
      "Content-Type",
      "application/xml; charset=utf-8"
    );

    // Vercel CDN caching: 5 minutes.
    res.setHeader(
      "Cache-Control",
      "public, s-maxage=300, stale-while-revalidate=600"
    );

    return res.status(200).send(xml);

  } catch (error) {
    console.error(
      "Galleonry sitemap generation failed:",
      error.message
    );

    res.setHeader("Cache-Control", "no-store");

    return res.status(502).send(
      "Sitemap temporarily unavailable"
    );
  }
}
