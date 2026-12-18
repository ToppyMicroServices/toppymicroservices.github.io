// A throwaway origin for exercising public files in CI. Nothing here is deployed.
const {createServer} = require("node:http");
const fs = require("node:fs/promises");
const {resolve} = require("node:path");
const {once} = require("node:events");

const root = resolve(__dirname, "../..");
const allowed = /^\/(?:(?:assets|education)\/(?:[\w-]+(?:\.[\w-]+)*\/)*[\w.-]+\.(?:html|js|css|png|svg|webp|jpg|woff2?|ico|webmanifest)|(?:index|theory|Economy_AI_ERA(?:_ja)?)\.html|favicon\.ico|(?:favicon-32|apple-touch-icon)\.png)$/;
const mime = {
  css: "text/css", html: "text/html", js: "text/javascript", png: "image/png",
  svg: "image/svg+xml", webmanifest: "application/manifest+json", woff2: "font/woff2",
  woff: "font/woff", ico: "image/x-icon", webp: "image/webp", jpg: "image/jpeg"
};

function policy({scripts, styles, analytics}) {
  // Individual style blocks may be approved by hash. Keep attributes disabled.
  const extra = analytics ? " https://plausible.io" : "";
  return [
    "default-src 'none'", "object-src 'none'", "base-uri 'none'",
    "frame-ancestors 'none'", "form-action 'self'", "script-src-attr 'none'",
    ["script-src 'self'" + extra, ...scripts].join(" "),
    ["style-src 'self'", ...styles].join(" "), "style-src-attr 'none'",
    "font-src 'self'", "img-src 'self' data:", "worker-src 'self'",
    "manifest-src 'self'", "connect-src 'self'" + extra, "report-uri /report"
  ].join("; ");
}

// Read a fixed snapshot of the public fixture before opening the socket.
// Requests only select entries in this map. Never use a URL in a file operation.
async function snapshot() {
  const files = new Map();
  async function add(path) {
    const file = root + path;
    if (!allowed.test(path) || await fs.realpath(file) !== file) return;
    const type = mime[path.split(".").pop()] + (path.endsWith(".html") ? "; charset=utf-8" : "");
    files.set(path, {type, data:await fs.readFile(file)});
  }
  async function visit(dir) {
    if (await fs.realpath(root + dir) !== root + dir) return;
    for (const entry of await fs.readdir(root + dir, {withFileTypes:true})) {
      const path = dir + "/" + entry.name;
      if (entry.isDirectory()) await visit(path);
      if (entry.isFile()) await add(path);
    }
  }
  for (const page of ["/index.html", "/theory.html", "/Economy_AI_ERA.html", "/Economy_AI_ERA_ja.html",
      "/favicon.ico", "/favicon-32.png", "/apple-touch-icon.png"]) {
    await add(page);
  }
  await visit("/assets");
  await visit("/education");
  return files;
}

async function serve(policies) {
  const files = await snapshot();
  let serving = true;
  const server = createServer((req, res) => {
    if (!serving) return req.socket.destroy();
    const fail = (code) => {res.writeHead(code); res.end();};
    if (req.headers.host !== "127.0.0.1:" + server.address().port) return fail(400);
    // Counts come from securitypolicyviolation in the browser. No report
    // payloads, cookies or request headers are logged or stored.
    if (req.method === "POST" && req.url === "/report") return fail(204);
    if (req.method !== "GET") return fail(405);
    let path = req.url.split("?")[0];
    if (/^\/education\/(?:quiz_rfc\d+|rfc_quizzes)(?:_ja)?$/.test(path)) path += ".html";
    const file = files.get(path);
    if (!file) return fail(404);
    res.setHeader("Content-Type", file.type);
    res.setHeader("Cache-Control", "no-cache");
    res.setHeader("X-Content-Type-Options", "nosniff");
    if (policies.has(path)) res.setHeader("Content-Security-Policy-Report-Only", policies.get(path));
    res.end(file.data);
  });
  server.listen(0, "127.0.0.1");
  await once(server, "listening");
  return {
    origin: "http://127.0.0.1:" + server.address().port,
    disconnect() { serving = false; server.closeAllConnections(); },
    close() { server.close(); server.closeAllConnections(); }
  };
}

module.exports = {serve, policy, root};
