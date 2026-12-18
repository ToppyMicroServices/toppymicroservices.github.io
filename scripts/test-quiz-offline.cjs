// Offline simulations use only built-in Node APIs. No application cookies or network.
'use strict';
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const {createHash} = require('node:crypto');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const origin = 'https://www.toppymicros.com';
const handlers = {};
const responses = new Map();
const removed = [];
const opened = new Set();
let fail = false;
let claimed = false;
let requests = 0;
let privateReply = false;
let noSpace = false;
const cache = {
  async put(key, value) {
    if (noSpace) throw Error('quota');
    assert(!key.includes('?'));
    responses.set(key, value.clone());
  },
  async match(key) { return responses.get(key)?.clone(); },
  async keys() { return [...responses.keys()].map(k => new Request(origin+k)); },
  async delete(r) { return responses.delete(new URL(r.url).pathname); }
};
const runtime = {
  URL, Request, Response, Headers,
  self: {
    location: new URL(origin+'/education/quiz-sw.js'),
    clients: {async claim() { claimed = true; }},
    addEventListener(type, fn) { handlers[type] = fn; }
  },
  caches: {
    async open(name) { opened.add(name); return cache; },
    async keys() { return ['unrelated-app', 'toppy-education-v1', ...opened]; },
    async delete(key) { removed.push(key); }
  },
  async fetch(input, options) {
    requests++;
    if (fail) throw Error('offline');
    if (typeof input === 'string') {
      assert.equal(options.credentials, 'omit');
      assert(fs.statSync(path.join(root, input)).isFile());
    }
    const url = new URL(input.url || input, origin);
    const html = /(?:\.html|quiz_rfc\d+)$/.test(url.pathname);
    const result = new Response('cached '+url.pathname, {
      headers: {
        'Content-Type': html ? 'text/html' : 'application/octet-stream',
        'Cache-Control': privateReply ? 'private, no-store' : 'public'
      }
    });
    Object.defineProperty(result, 'url', {value: url.href.replace(/\.html$/, '')});
    return result;
  }
};
vm.runInNewContext(fs.readFileSync(path.join(root, 'education/quiz-sw.js'), 'utf8'), runtime);

// Bind the cache name to every anonymous install target, including its path.
function coreVersion(paths) {
  const digest = createHash('sha256');
  for (const key of [...paths].sort()) {
    assert.match(key, /^\/(?:education|assets)\/[\w-]+(?:\.[\w-]+)+$/);
    const file = fs.readFileSync(path.join(root, key));
    // Use the checkout's logical text on Windows as well as Unix.
    const content = key.endsWith('.png') ? file
      : Buffer.from(file.toString('utf8').replace(/\r\n/g, '\n'));
    digest.update(key + '\0' + content.length + '\0').update(content);
  }
  return 'v2-' + digest.digest('hex').slice(0, 16);
}

function send(url, method='GET', headers={}) {
  let pending;
  handlers.fetch({request:{url:new URL(url, origin).href, headers:new Headers(headers), method, mode:'navigate'},
    respondWith(promise){ pending = promise; }});
  return pending;
}
(async function () {
  let pending;
  fail = true;
  handlers.install({waitUntil(p){pending=p;}});
  await assert.rejects(pending, /offline/);
  assert.deepEqual(removed, []);
  assert(!claimed);
  fail = false;
  handlers.install({waitUntil(p){pending=p;}});
  await pending;
  const core = responses.size;
  assert(core >= 14);
  const suffix = coreVersion(responses.keys());
  assert.deepEqual([...opened], ['toppy-education-' + suffix],
    'Update education/quiz-sw.js to use VERSION = FAMILY + "' + suffix + '"');
  handlers.activate({waitUntil(p){pending=p;}});
  await pending;
  assert(claimed);
  assert.deepEqual(removed, ['toppy-education-v1']);
  const afterInstall = requests;
  for (const location of ['/account', '/education/private', '/education/quiz_rfc8446?token=example',
    'https://example.org/education/quiz_rfc8446.html', '/education/quiz_rfc8446.html/extra']) {
    assert.equal(send(location), undefined);
  }
  for (const [method, headers] of [['POST', {}], ['GET', {Authorization:'test'}], ['GET', {Range:'bytes=0-2'}]]) {
    assert.equal(send('/education/quiz_rfc8446.html',method,headers), undefined);
  }
  assert.equal(requests, afterInstall);
  await send('/education/quiz_rfc8446.html?starter=5');
  privateReply = true;
  await send('/education/quiz_rfc8447.html');
  privateReply = false;
  fail = true;
  assert.equal((await send('/education/rfc_quizzes_ja')).status, 200);
  assert.equal((await send('/education/quiz_rfc8470.html')).status, 200);
  assert.equal((await send('/education/quiz.css?v=20261218-2')).status, 200);
  assert.equal((await send('/education/quiz_rfc8446')).status, 200);
  assert.equal((await send('/education/quiz_rfc8447')).status, 503);
  fail = false;
  noSpace = true;
  assert.equal((await send('/education/quiz_rfc8448')).status, 200);
  noSpace = false;
  for (let i=1000; i<1038; i++) await send('/education/quiz_rfc'+i+'.html');
  assert.equal(responses.size, core+32);
  assert(!responses.has('/education/quiz_rfc1000.html'));
  assert(responses.has('/education/quiz_rfc1037.html'));
  assert(responses.has('/education/quiz_rfc8470.html'));
  const registrations = [];
  const boot = fs.readFileSync(path.join(root, 'education/quiz-pwa.js'), 'utf8');
  for (const [pathname, secure] of [['/index.html', true], ['/education/a', false], ['/education/b', true]]) {
    vm.runInNewContext(boot, {location:{pathname}, window:{isSecureContext:secure},
      document:{querySelector(){return {};}},
      navigator:{serviceWorker:{async register(url, opts){registrations.push([url, opts.scope]);}}}});
  }
  assert.deepEqual(registrations,[['/education/quiz-sw.js','/education/']]);
  console.log('Quiz service worker and scope tests passed', suffix, core, 'core files');
})().catch(error=>{console.error(error);process.exitCode=1;});
