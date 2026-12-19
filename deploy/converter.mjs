// One public hostname, one private origin. Never proxy a user-supplied URL.
const read = new Set(["/", "/api/health", "/api/presentation-fonts", "/privacy/web/"]);
const write = new Set(["/api/extract", "/api/import/review", "/api/preview", "/api/export"]);
const asset = /^\/assets\/[A-Za-z0-9_.-]+\.(js|css|woff2?)$/;

function error(status, detail) {
  const headers = { "Cache-Control": "no-store" };
  if (status === 429) headers["Retry-After"] = "60";
  return Response.json({ detail }, { status, headers });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.origin !== env.PUBLIC_ORIGIN || url.search) return error(404, "Not found");
    const path = url.pathname;
    const post = request.method === "POST";
    if (post ? !write.has(path) :
        !["GET", "HEAD"].includes(request.method) || !(read.has(path) || asset.test(path))) {
      return error(404, "Not found");
    }
    const headers = new Headers();
    if (post) {
      if (request.headers.get("Origin") !== env.PUBLIC_ORIGIN) return error(403, "Unexpected origin");
      const type = path === "/api/extract" ? "application/octet-stream" : "application/json";
      if (request.headers.get("Content-Type")?.split(";")[0] !== type)
        return error(415, "Unexpected content type");
      if (Number(request.headers.get("Content-Length")) > 20 * 1024 ** 2)
        return error(413, "Request exceeds 20 MiB");
      headers.set("Content-Type", type);
      const name = request.headers.get("X-Filename");
      if (name && path === "/api/extract") headers.set("X-Filename", name);
    }
    const limiter = post ? env.CONVERSIONS : env.READS;
    const key = request.headers.get("CF-Connecting-IP") || "unknown";
    if (!(await limiter.limit({ key })).success) return error(429, "Too many requests. Retry in a minute.");
    try {
      const response = await env.ORIGIN.fetch("http://127.0.0.1:8080" + path, {
        method: request.method, headers, body: post ? request.body : null, redirect: "manual"
      });
      if (response.status >= 300 && response.status < 400) return error(502, "Unexpected redirect");
      if (response.status >= 500 && response.status !== 504) return error(503, "Converter unavailable");
      const result = new Response(response.body, response);
      result.headers.set("Cache-Control", "no-store");
      result.headers.set("Referrer-Policy", "no-referrer");
      result.headers.set("X-Content-Type-Options", "nosniff");
      result.headers.set("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'");
      return result;
    } catch {
      return error(503, "Converter unavailable");
    }
  }
};

