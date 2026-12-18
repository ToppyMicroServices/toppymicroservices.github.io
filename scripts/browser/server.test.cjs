const test = require("node:test");
const fs = require("node:fs/promises");
const assert = require("node:assert/strict");
const {serve, policy} = require("./server.cjs");

test("local policies are page-specific and report-only", async t => {
  const first = "/education/quiz_rfc8470.html";
  const candidate = policy({scripts:["'sha256-example'"], styles:[], analytics:false});
  const local = await serve(new Map([[first, candidate]]));
  t.after(() => local.close());
  const fileOperations = ["realpath", "readFile", "readdir"].map(op => t.mock.method(fs, op));
  for (const path of [first, "/education/quiz_rfc8470?v=1"]) {
    const r = await fetch(local.origin + path);
    assert.equal(r.status, 200);
    assert.equal(r.headers.get("content-security-policy"), null);
    assert.equal(r.headers.get("content-security-policy-report-only"), candidate);
    assert.doesNotMatch(candidate, /unsafe-inline|https:/);
    assert.match(await r.text(), /RFC 8470/);
  }
  for (const path of ["/education/quiz_rfc8470_ja", "/education/quiz-sw.js",
      "/education/quiz.webmanifest", "/assets/mathjax-3.2.2/tex-svg.js",
      "/favicon.ico", "/favicon-32.png", "/apple-touch-icon.png"]) {
    const r = await fetch(local.origin + path);
    assert.equal(r.status, 200);
    assert.equal(r.headers.get("content-security-policy-report-only"), null);
  }
  for (const path of ["/scripts/browser/server.cjs", "/.git/config", "/education/unknown.html"]) {
    assert.equal((await fetch(local.origin + path)).status, 404);
  }
  assert.equal((await fetch(local.origin + "/report", {method:"POST"})).status, 204);
  assert.equal((await fetch(local.origin + first, {method:"POST"})).status, 405);
  for (const op of fileOperations) assert.equal(op.mock.callCount(), 0);
});
