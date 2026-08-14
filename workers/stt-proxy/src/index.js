/**
 * xTalk hosted STT proxy — forwards POST /v1/stt to api.x.ai with server-side auth.
 *
 * Secrets: set XAI_API_KEY in Cloudflare Worker secrets (never in client or repo).
 * Rate limit: best-effort per-IP counter per worker isolate; add Cloudflare Rate
 * Limiting rules in production for stronger enforcement.
 */

const XAI_STT_URL = "https://api.x.ai/v1/stt";
const DEFAULT_RATE_LIMIT = 30; // requests per IP per minute
const RATE_WINDOW_MS = 60_000;

/** @type {Map<string, { count: number; resetAt: number }>} */
const buckets = new Map();

function clientIp(request) {
  return (
    request.headers.get("CF-Connecting-IP") ||
    request.headers.get("X-Forwarded-For")?.split(",")[0]?.trim() ||
    "unknown"
  );
}

function checkRateLimit(ip, limit) {
  const now = Date.now();
  let bucket = buckets.get(ip);
  if (!bucket || now >= bucket.resetAt) {
    bucket = { count: 0, resetAt: now + RATE_WINDOW_MS };
    buckets.set(ip, bucket);
  }
  bucket.count += 1;
  if (bucket.count > limit) {
    return false;
  }
  // Prune stale entries occasionally
  if (buckets.size > 10_000) {
    for (const [key, value] of buckets) {
      if (now >= value.resetAt) buckets.delete(key);
    }
  }
  return true;
}

function jsonError(status, message) {
  return new Response(JSON.stringify({ error: message }), {
    status,
    headers: {
      "Content-Type": "application/json",
      "Cache-Control": "no-store",
    },
  });
}

async function forwardStt(request, env) {
  const apiKey = (env.XAI_API_KEY || "").trim();
  if (!apiKey) {
    return jsonError(503, "STT proxy is not configured");
  }

  const ip = clientIp(request);
  const limit = parseInt(env.RATE_LIMIT_PER_MINUTE || "", 10) || DEFAULT_RATE_LIMIT;
  if (!checkRateLimit(ip, limit)) {
    return jsonError(429, "Rate limit exceeded — retry shortly");
  }

  const contentType = request.headers.get("Content-Type");
  if (!contentType || !contentType.toLowerCase().includes("multipart/form-data")) {
    return jsonError(400, "Content-Type must be multipart/form-data");
  }

  const upstream = await fetch(XAI_STT_URL, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${apiKey}`,
      "Content-Type": contentType,
    },
    body: request.body,
  });

  const responseHeaders = new Headers();
  const upstreamType = upstream.headers.get("Content-Type");
  if (upstreamType) {
    responseHeaders.set("Content-Type", upstreamType);
  }
  responseHeaders.set("Cache-Control", "no-store");

  return new Response(upstream.body, {
    status: upstream.status,
    headers: responseHeaders,
  });
}

export default {
  /**
   * @param {Request} request
   * @param {{ XAI_API_KEY?: string; RATE_LIMIT_PER_MINUTE?: string }} env
   */
  async fetch(request, env) {
    const url = new URL(request.url);

    if (request.method === "GET" && (url.pathname === "/" || url.pathname === "/health")) {
      return new Response(JSON.stringify({ ok: true, service: "xtalk-stt-proxy" }), {
        headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
      });
    }

    if (request.method === "POST" && url.pathname === "/v1/stt") {
      return forwardStt(request, env);
    }

    if (request.method === "OPTIONS") {
      return new Response(null, {
        status: 204,
        headers: {
          "Access-Control-Allow-Methods": "POST, GET, OPTIONS",
          "Access-Control-Allow-Headers": "Content-Type",
        },
      });
    }

    return jsonError(404, "Not found");
  },
};
