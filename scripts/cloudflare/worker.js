const releaseAssets = new Map(REPLACE_RELEASE_ASSETS);
const projectHosts = new Map([
  ["DMARC4all", "dmarc4all.toppymicros.com"],
  ["Kanariya-site", "ui.kanariya.toppymicros.com"],
  ["mta-sts.toppymicros.com", "mta-sts.toppymicros.com"],
]);

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    // GitHub Pages redirected these project prefixes to their own custom domains.
    const project = url.pathname.split("/", 2)[1];
    const projectHost = projectHosts.get(project);
    if (projectHost && (request.method === "GET" || request.method === "HEAD")) {
      url.protocol = "https:";
      url.host = projectHost;
      url.port = "";
      url.pathname = url.pathname.slice(project.length + 1) || "/";
      return Response.redirect(url.href, 301);
    }
    // The APT publisher verifies every file with redirects disabled.
    if (url.pathname === "/agents-secure-binding/index.html") {
      url.pathname = "/agents-secure-binding/";
      return env.ASSETS.fetch(new Request(url, request));
    }
    // The old .html alias and the product's directory both exist in the original site.
    if (["/products/vscode-pdfviewer-secure", "/products/vscode-pdfviewer-secure.html"].includes(url.pathname)) {
      url.pathname = "/products/vscode-pdfviewer-secure/";
      return Response.redirect(url.toString(), 308);
    }
    // Debian APT percent-encodes the tilde in prerelease version strings.
    const releaseUrl = releaseAssets.get(url.pathname.replace(/%7e/gi, "~"));
    if (!releaseUrl) {
      return env.ASSETS.fetch(request);
    }
    if (!["GET", "HEAD"].includes(request.method)) {
      return new Response(null, { status: 405, headers: { Allow: "GET, HEAD" } });
    }

    const headers = new Headers({ "Accept-Encoding": "identity", "User-Agent": "Toppy-APT-distribution" });
    for (const name of ["Range", "If-Range", "If-None-Match", "If-Modified-Since"]) {
      if (request.headers.has(name)) headers.set(name, request.headers.get(name));
    }
    const asset = await fetch(releaseUrl, { method: request.method, headers, redirect: "follow" });
    const responseHeaders = new Headers({ "X-Content-Type-Options": "nosniff" });
    if (url.hostname.endsWith(".pages.dev")) responseHeaders.set("X-Robots-Tag", "noindex");
    for (const name of ["Accept-Ranges", "Content-Length", "Content-Range", "ETag", "Last-Modified"]) {
      if (asset.headers.has(name)) responseHeaders.set(name, asset.headers.get(name));
    }
    if (asset.ok) {
      responseHeaders.set("Content-Type", "application/vnd.debian.binary-package");
      responseHeaders.set("Cache-Control", "public, max-age=3600");
    } else if (asset.status !== 304) {
      responseHeaders.set("Cache-Control", "no-store");
    }
    return new Response(asset.body, { status: asset.status, headers: responseHeaders });
  },
};
