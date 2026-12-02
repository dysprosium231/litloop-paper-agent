import { validateDownloadPath } from "../../_lib/release-proxy.mjs";

const PASSTHROUGH_HEADERS = [
  "content-type",
  "content-length",
  "content-disposition",
  "etag",
  "accept-ranges",
  "content-range",
  "last-modified",
];

async function handleRequest(context, method) {
  const { request, params } = context;
  const rawPath = params?.path;
  const segments = Array.isArray(rawPath)
    ? rawPath
    : typeof rawPath === "string" && rawPath
      ? rawPath.split("/")
      : [];

  const check = validateDownloadPath(segments);
  if (!check.ok) {
    return new Response(method === "HEAD" ? null : JSON.stringify({ error: check.error }), {
      status: check.status,
      headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });
  }

  const upstreamHeaders = new Headers({
    "User-Agent": "LitLoop-Download-Mirror/1.0 (+https://litloop.net)",
  });
  const range = request.headers.get("range");
  if (range && method === "GET") {
    upstreamHeaders.set("Range", range);
  }

  try {
    const upstreamResp = await fetch(check.upstreamUrl, {
      method,
      headers: upstreamHeaders,
      redirect: "follow",
    });

    if (!upstreamResp.ok && upstreamResp.status !== 206) {
      return new Response(
        method === "HEAD" ? null : JSON.stringify({ error: `Upstream HTTP ${upstreamResp.status}` }),
        {
          status: upstreamResp.status === 404 ? 404 : 502,
          headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
        },
      );
    }

    const outHeaders = new Headers();
    for (const h of PASSTHROUGH_HEADERS) {
      const val = upstreamResp.headers.get(h);
      if (val) outHeaders.set(h, val);
    }
    if (!outHeaders.has("content-disposition")) {
      outHeaders.set("content-disposition", `attachment; filename="${check.asset}"`);
    }
    outHeaders.set("cache-control", "public, max-age=3600");

    return new Response(method === "HEAD" ? null : upstreamResp.body, {
      status: upstreamResp.status,
      headers: outHeaders,
    });
  } catch (err) {
    return new Response(method === "HEAD" ? null : JSON.stringify({ error: String(err?.message || err) }), {
      status: 502,
      headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store" },
    });
  }
}

export async function onRequestGet(context) {
  return handleRequest(context, "GET");
}

export async function onRequestHead(context) {
  return handleRequest(context, "HEAD");
}
