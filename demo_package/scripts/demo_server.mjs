import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer, request as proxyRequest } from "node:http";
import { extname, join, normalize, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const scriptDir = resolve(fileURLToPath(new URL(".", import.meta.url)));
const projectRoot = resolve(scriptDir, "..", "..");
const distRoot = join(projectRoot, "frontend", "dist");
const host = "127.0.0.1";
const port = 5176;
const backend = { host: "127.0.0.1", port: 8011 };

if (!existsSync(join(distRoot, "index.html"))) {
  throw new Error("frontend/dist 不存在，请先运行 npm run build。");
}

const mime = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".woff2": "font/woff2",
};

function proxy(req, res) {
  const upstream = proxyRequest({
    hostname: backend.host,
    port: backend.port,
    path: req.url,
    method: req.method,
    headers: { ...req.headers, host: `${backend.host}:${backend.port}` },
  }, (upstreamResponse) => {
    res.writeHead(upstreamResponse.statusCode ?? 502, upstreamResponse.headers);
    upstreamResponse.pipe(res);
  });
  upstream.on("error", () => {
    res.writeHead(502, { "content-type": "application/json; charset=utf-8" });
    res.end(JSON.stringify({ detail: "AutoLab backend unavailable" }));
  });
  req.pipe(upstream);
}

createServer((req, res) => {
  const pathname = new URL(req.url ?? "/", `http://${host}:${port}`).pathname;
  if (pathname === "/health" || pathname.startsWith("/api/")) {
    proxy(req, res);
    return;
  }

  const requested = normalize(decodeURIComponent(pathname)).replace(/^([/\\])+/, "");
  let filePath = resolve(distRoot, requested || "index.html");
  if (!filePath.startsWith(resolve(distRoot))) {
    res.writeHead(403);
    res.end("Forbidden");
    return;
  }
  if (!existsSync(filePath) || !statSync(filePath).isFile()) {
    filePath = join(distRoot, "index.html");
  }
  res.writeHead(200, {
    "content-type": mime[extname(filePath).toLowerCase()] ?? "application/octet-stream",
    "cache-control": filePath.endsWith("index.html") ? "no-cache" : "public, max-age=3600",
  });
  if (req.method === "HEAD") {
    res.end();
    return;
  }
  createReadStream(filePath).pipe(res);
}).listen(port, host, () => {
  console.log(`AutoLab production demo: http://${host}:${port}/`);
});
