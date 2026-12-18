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

async function candidates(page) {
  const policies = new Map();
  const hash = text => "'sha256-" + createHash("sha256").update(text).digest("base64") + "'";
  const names = ["index", "theory", "Economy_AI_ERA", "Economy_AI_ERA_ja",
    "education/rfc_quizzes", "education/rfc_quizzes_ja"];
  for (const path of [...names.map(n => "/" + n + ".html"), ...drills.keys()]) {
    // Parse inert markup to preserve the whitespace and line endings Chrome
    // uses. These are trial hashes, never an automatic production allowlist.
    const blocks = await page.evaluate(html => {
      const doc = new DOMParser().parseFromString(html, "text/html");
      const scripts = Array.from(doc.scripts);
      return {
        scripts: scripts.filter(s => !s.src && ["", "module", "application/javascript",
          "text/javascript"].includes(s.type)).map(s => s.textContent),
        styles: Array.from(doc.querySelectorAll("style"), s => s.textContent),
        analytics: scripts.some(s => s.src.startsWith("https://plausible.io/"))
      };
    }, readFileSync(root + path, "utf8"));
    policies.set(path, policy({scripts:blocks.scripts.map(hash), styles:blocks.styles.map(hash),
      analytics:blocks.analytics}));
  }
  return policies;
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

async function offline(context, page, local) {
  const path = "/education/quiz_rfc9111_ja";
  await page.goto(local.origin + path);
  await page.waitForFunction(() => navigator.serviceWorker.controller);
  assert.equal(await page.evaluate(async () => (await navigator.serviceWorker.ready).scope),
    local.origin + "/education/");
  await page.waitForFunction(async key => !!await caches.match(key), path + ".html");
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
    for (const path of policies.keys()) {
      if (drills.has(path)) continue;
      const response = await page.goto(local.origin + path);
      assert.equal(response.status(), 200);
      assert.equal(response.headers()["content-security-policy-report-only"], policies.get(path));
      if (!path.startsWith("/education/")) {
        assert.equal(await page.evaluate(() => navigator.serviceWorker.controller === null), true);
      }
      if (path === "/theory.html") {
        await page.evaluate(() => window.MathJax.startup.promise);
        const math = await page.locator("mjx-container").count();
        assert.ok(math > 0);
        assert.equal(await page.locator('mjx-merror,[data-mjx-error],[data-mml-node="merror"]').count(), 0);
        console.log(math, "MathJax containers, no math errors");
      }
    }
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
    assert.ok(summary["style-src-attr"] > 0, "Style probe did not report");
    assert.deepEqual(Object.keys(summary).filter(d => !d.startsWith("style-src")), []);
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
