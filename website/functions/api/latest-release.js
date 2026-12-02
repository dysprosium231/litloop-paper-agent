import { REPO_SLUG, formatLatestRelease } from "../_lib/release-proxy.mjs";

const CACHE_TTL = 300;
const API_URL = `https://api.github.com/repos/${REPO_SLUG}/releases/latest`;

export async function onRequestGet(context) {
  const { request, env } = context;
  const cache = typeof caches !== "undefined" ? caches.default : null;
  const cacheKey = new Request(new URL("/api/latest-release", request.url).toString(), { method: "GET" });

  if (cache) {
    const cached = await cache.match(cacheKey);
    if (cached) return cached;
  }

  const headers = {
    Accept: "application/vnd.github+json",
    "User-Agent": "LitLoop-Website/1.0 (+https://litloop.net)",
  };
  if (env && env.GITHUB_TOKEN) {
    headers.Authorization = `Bearer ${env.GITHUB_TOKEN}`;
  }

  try {
    const resp = await fetch(API_URL, { headers });
    if (!resp.ok) {
      return new Response(
        JSON.stringify({
          ok: false,
          fallback: true,
          status: resp.status,
          error: `GitHub API returned HTTP ${resp.status}`,
          html_url: `https://github.com/${REPO_SLUG}/releases/latest`,
        }),
        {
          status: 200,
          headers: {
            "content-type": "application/json; charset=utf-8",
            "cache-control": "public, max-age=60",
          },
        },
      );
    }
    const raw = await resp.json();
    const formatted = { ok: true, ...formatLatestRelease(raw) };
    const out = new Response(JSON.stringify(formatted), {
      status: 200,
      headers: {
        "content-type": "application/json; charset=utf-8",
        "cache-control": `public, max-age=${CACHE_TTL}, s-maxage=${CACHE_TTL}`,
      },
    });
    if (cache) {
      context.waitUntil(cache.put(cacheKey, out.clone()));
    }
    return out;
  } catch (err) {
    return new Response(
      JSON.stringify({
        ok: false,
        fallback: true,
        error: String(err?.message || err),
        html_url: `https://github.com/${REPO_SLUG}/releases/latest`,
      }),
      {
        status: 200,
        headers: {
          "content-type": "application/json; charset=utf-8",
          "cache-control": "public, max-age=60",
        },
      },
    );
  }
}

export async function onRequestHead(context) {
  const res = await onRequestGet(context);
  return new Response(null, { status: res.status, headers: res.headers });
}
