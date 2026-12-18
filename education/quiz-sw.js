// Public, same-origin education files only. Scores and preferences live in the
// existing quiz runtime. Never put cookie, query or authorization data in keys.
const FAMILY = "toppy-education-";
// Refresh this suffix with node scripts/test-quiz-offline.cjs after a CORE edit.
const VERSION = FAMILY + "v2-4929904e74570679";
const CORE = [
  "/education/rfc_quizzes.html", "/education/rfc_quizzes_ja.html",
  "/education/quiz_rfc8470.html", "/education/quiz_rfc8470_ja.html",
  "/education/quiz.css", "/education/quiz_template_skeleton.css",
  "/education/quiz_template_skeleton.js", "/education/quiz-pwa.js",
  "/education/a2a_rfc_map.css", "/education/a2a_rfc_map.js",
  "/education/og-brand-clean.min.png", "/education/quiz.webmanifest",
  "/education/quiz-icon-192.png", "/education/quiz-icon-512.png",
  "/assets/global.js"
];
const LIMIT = 32;

function keyFor(url) {
  if (url.origin !== self.location.origin || url.username || url.password) return null;
  const path = url.pathname;
  if (CORE.includes(path)) return path;
  if (/^\/education\/(?:rfc_quizzes(?:_ja)?|quiz_(?:rfc[0-9]+(?:_ja)?|a2a_design(?:_ja)?|finance_terms(?:_en)?|k_terms(?:_ja)?))(?:\.html)?$/.test(path)) {
    return path.endsWith(".html") ? path : path + ".html";
  }
  return null;
}

function reusable(response, key) {
  if (!response || response.status !== 200 || response.type === "opaque") return false;
  if (response.url && keyFor(new URL(response.url)) !== key) return false;
  const h = response.headers;
  const mime = h.get("content-type") || "";
  if (key.endsWith(".html") && !/^text\/html\b/i.test(mime)) return false;
  if (!key.endsWith(".html") && /^text\/html\b/i.test(mime)) return false;
  return !/\b(no-store|private)\b/i.test(h.get("cache-control") || "") &&
    !/(?:\*|cookie|authorization)/i.test(h.get("vary") || "");
}

async function save(cache, key, response) {
  if (!reusable(response, key)) return false;
  // Cache the final response under the stable key, including on clean-URL hosts.
  const headers = new Headers(response.headers);
  for (const field of ["content-encoding", "content-length", "set-cookie"]) headers.delete(field);
  await cache.put(key, new Response(await response.blob(), {headers, status: 200}));
  if (!CORE.includes(key)) {
    const visited = (await cache.keys()).filter(r => !CORE.includes(new URL(r.url).pathname));
    for (const r of visited.slice(0, Math.max(0, visited.length - LIMIT))) await cache.delete(r);
  }
  return true;
}

self.addEventListener("install", event => {
  event.waitUntil((async () => {
    const cache = await caches.open(VERSION);
    await Promise.all(CORE.map(async key => {
      const response = await fetch(key, {credentials: "omit", cache: "reload"});
      if (!await save(cache, key, response)) throw Error("Unavailable quiz asset");
    }));
  })());
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    const old = (await caches.keys()).filter(k => k.startsWith(FAMILY) && k !== VERSION);
    await Promise.all(old.map(k => caches.delete(k)));
    await self.clients.claim();
  })());
});

async function onlineFirst(request, key) {
  let response;
  try {
    response = await fetch(request);
  } catch {
    const cached = await caches.open(VERSION).then(c => c.match(key)).catch(() => null);
    if (cached) return cached;
    if (request.mode === "navigate") {
      return new Response('<!doctype html><html lang="en"><meta charset="utf-8"><title>Offline</title>' +
        '<h1>This quiz is not saved offline</h1><p>Reconnect to open it for the first time.</p>' +
        '<p lang="ja">この教材は未保存です. 初回はオンラインで開いてください.</p>' +
        '<a href="/education/rfc_quizzes.html">Courses</a> | ' +
        '<a lang="ja" href="/education/rfc_quizzes_ja.html">コース一覧</a></html>',
        {status: 503, headers: {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"}});
    }
    return Response.error();
  }
  // A quota error must never replace a successful network response.
  try {
    if (reusable(response, key)) await save(await caches.open(VERSION), key, response.clone());
  } catch { /* best effort */ }
  return response;
}

self.addEventListener("fetch", event => {
  const r = event.request;
  if (r.method !== "GET" || r.headers.has("authorization") || r.headers.has("range")) return;
  const url = new URL(r.url);
  const key = keyFor(url);
  if (!key) return;
  // Allow public version and display options. Bypass unknown query parameters.
  if ([...url.searchParams.keys()].some(k => !["v", "starter", "mode", "limit"].includes(k))) return;
  event.respondWith(onlineFirst(r, key));
});
