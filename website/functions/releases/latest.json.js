import { REPO_SLUG, rewriteLatestJson } from "../_lib/release-proxy.mjs";

const CACHE_TTL = 300;
const UPSTREAM = `https://github.com/${REPO_SLUG}/releases/latest/download/latest.json`;

export async function onRequestGet(context) {
  const { request } = context;
  const cache = typeof caches !== "undefined" ? caches.default : null;
  const cacheKey = new Request(new URL("/releases/latest.json", request.url).toString(), { method: "GET" });

  if (cache) {
    const cached = await cache.match(cacheKey);
    if (cached) return cached;
  }

  try {
    const resp = await fetch(UPSTREAM, {
      headers: { "User-Agent": "LitLoop-Updater-Mirror/1.0 (+https://litloop.net)" },
      redirect: "follow",
    });
    if (!resp.ok) {
      return new Response(JSON.stringify({ error: `Upstream HTTP ${resp.status}` }), {
        status: resp.status === 404 ? 404 : 502,
        headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
      });
    }
    const raw = await resp.json();
    const rewritten = rewriteLatestJson(raw);
    const out = new Response(JSON.stringify(rewritten), {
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
    return new Response(JSON.stringify({ error: String(err?.message || err) }), {
      status: 502,
      headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });
  }
}

export async function onRequestHead(context) {
  const res = await onRequestGet(context);
  return new Response(null, { status: res.status, headers: res.headers });
}
