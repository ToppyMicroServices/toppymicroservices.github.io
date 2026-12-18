// Browser regression checks for the published HTML. Use a disposable Chrome
// profile and loopback only. The site and its production headers are untouched.
const assert = require("node:assert/strict");
const {createHash} = require("node:crypto");
const {readFileSync, readdirSync} = require("node:fs");
const {chromium} = require("playwright-core");
const {serve, policy, root} = require("./server.cjs");

const drills = new Map();
const quizDir = root + "/scripts/quizzes/";
for (const name of readdirSync(quizDir).filter(n => /^rfc\d+\.json$/.test(n)).sort()) {
  const {rfc, questions} = JSON.parse(readFileSync(quizDir + name, "utf8"));
  for (const language of ["", "_ja"]) {
    drills.set("/education/quiz_rfc" + rfc + language + ".html", questions.length);
  }
}

const quizzes = readdirSync(root + "/education")
  .filter(name => /^quiz_rfc\d+(?:_ja)?\.html$/.test(name))
  .sort().map(name => "/education/" + name);
for (const path of drills.keys()) assert.ok(quizzes.includes(path), path);

const hash = text => "'sha256-" + createHash("sha256").update(text).digest("base64") + "'";
// Per-page trial only. The bundled MathJax 3.2.2 inserts SVG rules and
// three context-menu stylesheets, even with the menu render action disabled.
// A dependency change requires reviewing the emitted CSS again.
const mathStyles = [
  "'sha256-h5LOiLhk6wiJrGsG5ItM0KimwzWQH/yAcmoJDJL//bY='", // MJX-SVG-styles
  "'sha256-JLEjeN9e5dGsz5475WyRaoA4eQOdNPxDIeUhclnJDCE='", // .CtxtMenu_InfoClose
  "'sha256-mQyxHEuwZJqpxCw3SLmc4YOySNKXunyu2Oiz1r3/wAE='", // .CtxtMenu_MenuClose
  "'sha256-OCf+kv5Asiwp++8PIevKBYSgnNLNUZvxAp4a7wMLuKA='", // .CtxtMenu_Menu
];

async function candidates(page) {
  const policies = new Map();
  const names = ["index", "theory", "Economy_AI_ERA", "Economy_AI_ERA_ja",
    "education/rfc_quizzes", "education/rfc_quizzes_ja"];
  for (const path of [...names.map(n => "/" + n + ".html"), ...quizzes]) {
    // Parse inert markup to preserve the whitespace and line endings Chrome
    // uses. These are trial hashes, never an automatic production allowlist.
    const blocks = await page.evaluate(html => {
      const doc = new DOMParser().parseFromString(html, "text/html");
      const scripts = Array.from(doc.scripts);
      return {
        scripts: scripts.filter(s => !s.src && ["", "module", "application/javascript",
          "text/javascript"].includes(s.type)).map(s => s.textContent),
        attributes: doc.querySelectorAll("[style]").length,
        styles: Array.from(doc.querySelectorAll("style"), s => s.textContent),
        analytics: scripts.some(s => s.src.startsWith("https://plausible.io/"))
      };
    }, readFileSync(root + path, "utf8"));
    assert.equal(blocks.attributes, 0, "Inline style attribute in " + path);
    const styles = blocks.styles.map(hash);
    if (path === "/theory.html") styles.push(...mathStyles);
    policies.set(path, policy({scripts:blocks.scripts.map(hash), styles, analytics:blocks.analytics}));
  }
  return policies;
}

// A separate page keeps the intentional violation out of the site measurements.
async function checkReporter(context, origin) {
  const probe = await context.newPage();
  try {
    assert.equal((await probe.goto(origin + "/index.html")).status(), 200);
    assert.ok(await probe.evaluate(() => new Promise(resolve => {
      const timer = setTimeout(() => resolve(false), 3000);
      document.addEventListener("securitypolicyviolation", e => {
        if (e.disposition !== "report" || e.effectiveDirective !== "style-src-attr") return;
        clearTimeout(timer);
        resolve(true);
      });
      const span = document.body.appendChild(document.createElement("span"));
      span.setAttribute("style", "display:none");
    })), "Style probe did not report");
  } finally {
    await probe.close();
  }
}

// Older drills have different controls and can include free-text answers.
async function checkLegacy(page, path) {
  const result = await page.evaluate(() => {
    const rows = document.querySelectorAll("article.q");
    const single = document.querySelector('article.q[data-type="mc"]');
    if (single) single.querySelector('input[value="' + single.dataset.answer + '"]').click();
    const score = document.querySelector("#score-badge").textContent;
    const reveal = document.querySelector("#bottomShowAnswers");
    if (reveal) reveal.click();
    const table = document.querySelector("#results-bottom table");
    return {count:rows.length, single:!!single, score, visible:!reveal || !!table?.offsetWidth};
  });
  assert.ok(result.count > 0, path);
  if (result.single) assert.equal(result.score, "1 / " + result.count, path);
  assert.ok(result.visible, "Results hidden " + path);
}

async function exercise(page, url, count) {
  assert.equal((await page.goto(url)).status(), 200, url);
  const score = () => page.locator("#score-badge").textContent();
  const observed = await page.evaluate(() => {
    const toggle = document.querySelector("#toggleProgressStorage");
    if (!toggle.checked) toggle.click();
    const rows = Array.from(document.querySelectorAll("article.q"));
    const first = rows[0];
    if (first.dataset.type === "mc") {
      first.querySelector('input:not([value="' + first.dataset.answer + '"])').click();
      if (!document.querySelector("#score-badge").textContent.startsWith("0 /")) {
        throw new Error("Incorrect answer scored");
      }
    }
    for (const row of rows) {
      for (const value of row.dataset.answer.split(",")) {
        row.querySelector('input[value="' + value + '"]').click();
      }
      if (row.dataset.type === "ms") row.querySelector(".question-submit").click();
    }
    document.querySelector("#bottomShowAnswers").click();
    const table = document.querySelector("#results-bottom .table-wrapper");
    const outside = document.documentElement.scrollWidth - innerWidth;
    const wide = outside <= 1 ? [] : [...document.querySelectorAll(".container *")]
      .filter(el => el.getBoundingClientRect().right > innerWidth + 1 && !el.closest("table"))
      .slice(0, 4).map(el => [el.tagName, el.className, el.clientWidth]);
    return {count:rows.length, results:!!table && table.scrollWidth > table.clientWidth &&
      getComputedStyle(table).overflowX === "auto", overflow:outside, wide};
  });
  assert.equal(observed.count, count, url);
  assert.ok(observed.results, url);
  const perfect = count + " / " + count;
  assert.equal(await score(), perfect, url);
  await page.reload();
  assert.equal(await score(), perfect, "Restore " + url);
  await page.locator("#toggleProgressStorage").evaluate(e => e.click());
  await page.reload();
  assert.equal(await score(), "0 / " + count, "Opt out " + url);
  return observed;
}

// Seed just the previous public cache, never a real user profile.
async function seedPreviousCache(page) {
  await page.evaluate(async () => {
    const old = await caches.open("toppy-education-v1");
    await old.put("/education/quiz.css", new Response("stale"));
    await caches.open("unrelated-app");
  });
}

async function checkCoreRefresh(page) {
  await page.waitForFunction(() => navigator.serviceWorker.controller?.state === "activated");
  // Neither drill has been opened online in this profile.
  const paths = ["/education/quiz.css", "/education/quiz_template_skeleton.js",
    "/education/quiz_rfc8470.html", "/education/quiz_rfc8470_ja.html"];
  const saved = await page.evaluate(async keys => {
    const names = await caches.keys();
    const current = names.filter(k => k.startsWith("toppy-education-"));
    if (current.length !== 1 || current[0] === "toppy-education-v1") {
      throw new Error("Unexpected active quiz caches " + current.join(", "));
    }
    const cache = await caches.open(current[0]);
    const files = await Promise.all(keys.map(async key => (await cache.match(key))?.text()));
    return {other:names.includes("unrelated-app"), files};
  }, paths);
  assert.ok(saved.other);
  paths.forEach((path, i) => {
    assert.ok(typeof saved.files[i] === "string", "Uncached " + path);
    assert.equal(hash(saved.files[i]), hash(readFileSync(root + path)), "Stale " + path);
  });
  console.log("Previous core replaced, unrelated cache kept and both preloaded drills verified");
}

async function offline(context, page, local) {
  const path = "/education/quiz_rfc9111_ja";
  await page.goto(local.origin + path);
  await page.waitForFunction(() => navigator.serviceWorker.controller);
  assert.equal(await page.evaluate(async () => (await navigator.serviceWorker.ready).scope),
    local.origin + "/education/");
  assert.ok(await page.evaluate(async key => !!await caches.match(key), path + ".html"));
  await page.goto("about:blank");
  local.disconnect();
  await context.setOffline(true);
  const hit = await page.goto(local.origin + path);
  assert.ok(hit.fromServiceWorker() && hit.ok());
  const total = drills.get(path + ".html");
  assert.equal(await page.locator("article.q").count(), total);
  await page.evaluate(() => {
    const row = document.querySelector("article.q");
    for (const value of row.dataset.answer.split(",")) {
      row.querySelector('input[value="' + value + '"]').click();
    }
    if (row.dataset.type === "ms") row.querySelector(".question-submit").click();
  });
  assert.equal(await page.locator("#score-badge").textContent(), "1 / " + total);
  const miss = await page.goto(local.origin + "/education/quiz_rfc999999");
  assert.ok(miss.fromServiceWorker());
  assert.equal(miss.status(), 503);
  assert.match(await page.locator("h1").textContent(), /not saved offline/);
  console.log("Worker scope, offline scoring and uncached navigation passed");
}

async function check(browser) {
  console.log("Chrome", browser.version());
  const context = await browser.newContext({viewport:{width:375, height:812}, acceptDownloads:false});
  let local;
  await context.route("**/*", route => {
    const url = new URL(route.request().url());
    return local && url.origin === local.origin ? route.continue() : route.abort();
  });
  const page = await context.newPage();
  page.setDefaultTimeout(10000);
  const reports = new Map(), errors = [];
  page.on("pageerror", e => errors.push(new URL(page.url()).pathname + " " + e.name));
  await page.exposeFunction("countReport", (path, directive) => {
    if (!reports.has(path)) reports.set(path, new Set());
    reports.get(path).add(directive);
  });
  await page.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", e => {
      if (e.disposition === "report") window.countReport(location.pathname, e.effectiveDirective);
    });
  });
  const policies = await candidates(page);
  local = await serve(policies);
  try {
    await checkReporter(context, local.origin);
    for (const path of policies.keys()) {
      if (drills.has(path)) continue;
      const response = await page.goto(local.origin + path);
      assert.equal(response.status(), 200);
      assert.equal(response.headers()["content-security-policy-report-only"], policies.get(path));
      if (!path.startsWith("/education/")) {
        assert.equal(await page.evaluate(() => navigator.serviceWorker.controller === null), true);
      }
      if (path === "/index.html") await seedPreviousCache(page);
      if (path === "/education/rfc_quizzes.html") await checkCoreRefresh(page);
      if (quizzes.includes(path)) await checkLegacy(page, path);
      if (path === "/theory.html") {
        await page.evaluate(() => window.MathJax.startup.promise);
        const math = await page.locator("mjx-container").count();
        assert.ok(math > 0);
        assert.equal(await page.locator('mjx-merror,[data-mjx-error],[data-mml-node="merror"]').count(), 0);
        console.log(math, "MathJax containers, no math errors");
        const css = await page.locator("style").evaluateAll(nodes => nodes
          .filter(n => n.id === "MJX-SVG-styles" || n.textContent.startsWith(".CtxtMenu_"))
          .map(n => n.textContent));
        assert.deepEqual(css.map(hash).sort(), [...mathStyles].sort(),
          "Review the bundled MathJax stylesheets");
        console.log(css.length, "MathJax stylesheet hashes verified");
      }
    }
    console.log(policies.size, "pages without static style attributes,", quizzes.length - drills.size, "legacy drills checked");
    assert.ok(drills.size > 0);
    const overflows = [];
    for (const [path, count] of drills) {
      for (const target of [path.replace(/\.html$/, ""), path]) {
        const seen = await exercise(page, local.origin + target, count);
        if (seen.overflow > 1) overflows.push([target, seen.overflow, seen.wide]);
      }
    }
    console.log(drills.size, "quiz pages with both paths and", 2 * Array.from(drills.values())
      .reduce((a,b) => a + b, 0), "answers, progress restore and opt-out passed");
    await offline(context, page, local);
    const summary = {};
    for (const directives of reports.values()) {
      for (const name of directives) summary[name] = (summary[name] || 0) + 1;
    }
    console.log("Report-only path counts by directive", JSON.stringify(summary));
    console.log("Theory directives", Array.from(reports.get("/theory.html") || []).sort());
    assert.equal(overflows.length, 0, "Wide pages " + JSON.stringify(overflows.slice(0, 5)));
    assert.deepEqual([...reports.keys()], [], "Unexpected reports " + JSON.stringify([...reports.keys()].slice(0, 5)));
    assert.deepEqual(errors, []);
  } finally {
    local.close();
  }
}

(async () => {
  const browser = await chromium.launch({channel:"chrome", chromiumSandbox:true,
    args:["--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1"]});
  try { await check(browser); } finally { await browser.close(); }
})().catch(e => {console.error(e); process.exitCode = 1;});
