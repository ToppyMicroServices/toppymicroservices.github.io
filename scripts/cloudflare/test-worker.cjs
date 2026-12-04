const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");

async function main() {
  const site = process.argv[2];
  const source = fs.readFileSync(path.join(site, "_worker.js"), "utf8");
  const { default: worker } = await import("data:text/javascript;base64," + Buffer.from(source).toString("base64"));
  const routes = JSON.parse(fs.readFileSync(path.join(site, "_routes.json"))).include;
  const origin = "https://www.toppymicros.com";
  const env = { ASSETS: { fetch: req => new Response(new URL(req.url).pathname) } };
  const get = (p, options = {}) => worker.fetch(new Request(origin + p, options), env);
  for (const [prefix, target] of [
    ["DMARC4all", "dmarc4all.toppymicros.com"], ["Kanariya-site", "ui.kanariya.toppymicros.com"],
    ["mta-sts.toppymicros.com", "mta-sts.toppymicros.com"],
  ]) {
    assert(routes.includes("/" + prefix) && routes.includes("/" + prefix + "/*"));
    for (const suffix of ["", "/", "/old/path?k=1"]) {
      const res = await get("/" + prefix + suffix);
      assert.equal(res.status, 301);
      assert.equal(res.headers.get("Location"), "https://" + target + (suffix || "/"));
    }
    assert.equal((await get("/" + prefix + "-other")).status, 200);
  }
  assert.equal(await (await get("/agents-secure-binding/index.html")).text(), "/agents-secure-binding/");
  assert.equal((await get("/products/vscode-pdfviewer-secure.html")).status, 308);
  const publication = JSON.parse(fs.readFileSync(path.join(site, "agents-secure-binding/publication.json")));
  for (const name of Object.keys(publication.files).filter(n => n.endsWith(".deb"))) {
    const file = "agents-secure-binding/" + name;
    if (fs.existsSync(path.join(site, file))) continue;
    let upstream;
    global.fetch = async (url, opts) => {
      upstream = url;
      assert.equal(opts.headers.get("Range"), "bytes=0-1");
      return new Response("ab", {status: 206, headers: {"Content-Range": "bytes 0-1/100"}});
    };
    const res = await get("/" + file.replaceAll("~", "%7E"), {headers: {Range: "bytes=0-1"}});
    assert.match(upstream, /^https:\/\/github\.com\/ToppyMicroServices\/agents-secure-binding\/releases\/download\//);
    assert.equal(res.status, 206);
    assert.equal(res.headers.get("Content-Range"), "bytes 0-1/100");
    assert.equal(res.headers.get("X-Robots-Tag"), null);
  }
  const headers = fs.readFileSync(path.join(site, "_headers"), "utf8");
  for (const block of headers.trim().split(/\n\s*\n/)) {
    if (block.includes("noindex")) assert.match(block.split("\n")[0], /^https:\/\/[^/]+\.pages\.dev\//);
  }
  assert.match(headers, /X-Content-Type-Options: nosniff/i);
  console.log("Worker and response-header checks passed.");
}

main().catch(err => { console.error(err); process.exitCode = 1; });
