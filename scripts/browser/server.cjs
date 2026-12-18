// A throwaway origin for exercising public files in CI. Nothing here is deployed.
const {createServer} = require("node:http");
const {readFile, realpath} = require("node:fs/promises");
const {resolve} = require("node:path");
const {once} = require("node:events");

const root = resolve(__dirname, "../..");
const allowed = /^\/(?:(?:assets|education)\/(?:[\w-]+(?:\.[\w-]+)*\/)*[\w.-]+\.(?:html|js|css|png|svg|webp|jpg|woff2?|ico|webmanifest)|(?:index|theory|Economy_AI_ERA(?:_ja)?)\.html)$/;
const mime = {
  css: "text/css", html: "text/html", js: "text/javascript", png: "image/png",
  svg: "image/svg+xml", webmanifest: "application/manifest+json", woff2: "font/woff2",
  woff: "font/woff", ico: "image/x-icon", webp: "image/webp", jpg: "image/jpeg"
};

function policy({scripts, styles, analytics}) {
  // An intentionally strict style probe. Report dynamic MathJax styles and
  // style attributes rather than treating blanket inline permission as a fix.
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

async function serve(policies) {
  let serving = true;
  const server = createServer(async (req, res) => {
    if (!serving) return req.socket.destroy();
    const fail = (code) => {res.writeHead(code); res.end();};
    if (req.headers.host !== "127.0.0.1:" + server.address().port) return fail(400);
    // Counts come from securitypolicyviolation in the browser. No report
    // payloads, cookies or request headers are logged or stored.
    if (req.method === "POST" && req.url === "/report") return fail(204);
    if (req.method !== "GET") return fail(405);
    let path = req.url.split("?")[0];
    if (/^\/education\/(?:quiz_rfc\d+|rfc_quizzes)(?:_ja)?$/.test(path)) path += ".html";
    if (!allowed.test(path)) return fail(404);
    const file = root + path;
    try {
      if (await realpath(file) !== file) return fail(404);
      const data = await readFile(file);
      res.setHeader("Content-Type", mime[path.split(".").pop()] + (path.endsWith(".html") ? "; charset=utf-8" : ""));
      res.setHeader("Cache-Control", "no-cache");
      res.setHeader("X-Content-Type-Options", "nosniff");
      if (policies.has(path)) res.setHeader("Content-Security-Policy-Report-Only", policies.get(path));
      res.end(data);
    } catch {
      fail(404);
    }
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
