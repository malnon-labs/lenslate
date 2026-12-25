// Runs browser-extension/background.js against a mocked extension API (no browser needed). Exit code 0 = all passed.
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(__dirname + "/../../browser-extension/background.js", "utf8");
const same = (a, b, m) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b), m);

// a page element: attributes, and `src` / `currentSrc` as the browser derives them
function el(attrs, parent) {
  return { a: { ...attrs }, parentElement: parent || null, complete: true, naturalWidth: 800, naturalHeight: 1200,
    getAttribute(n) { return n in this.a ? this.a[n] : null; }, setAttribute(n, v) { this.a[n] = String(v); },
    removeAttribute(n) { delete this.a[n]; }, hasAttribute(n) { return n in this.a; },
    get src() { return this.a.src || ""; }, set src(v) { this.a.src = v; },
    get currentSrc() { const s = this.parentElement && this.parentElement.sources.find((x) => x.a.srcset);
                       return s ? s.a.srcset : (this.a.srcset || this.a.src || ""); } };
}

function sandbox({ native, settings = {}, stored = { settings }, bytes = [1], images = [], answers = {}, during = () => {}, deadFrame = null, frames = null, installed = true }) {
  const calls = { scripts: [], native: [], menus: [], updates: [], ports: 0, closed: 0, badges: [], alerts: [] };
  const on = {};
  const listen = (k) => ({ addListener: (f) => (on[k] = f), removeListener: () => {} });
  const page = { window: {}, document: { images }, alert: (m) => calls.alerts.push(m) };
  vm.createContext(page);
  const api = {
    storage: { local: { get: async (k) => (k in stored ? { [k]: stored[k] } : {}), set: async (o) => { Object.assign(stored, o); } } },
    runtime: { onInstalled: listen("installed"), onStartup: listen("startup"), onMessage: listen("message"),
      sendNativeMessage: async (host, msg) => { calls.native.push([host, msg]); if (native instanceof Error) throw native; return native; },
      connectNative: () => {
        calls.ports++;
        let msgL, discL;
        return { onMessage: { addListener: (f) => (msgL = f) }, onDisconnect: { addListener: (f) => (discL = f) },
          disconnect() { calls.closed++; },
          postMessage(msg) { calls.native.push(["port", msg]);
            const r = answers[Buffer.from(msg.image, "base64").toString()];
            setImmediate(async () => { await during(click); r === "die" ? discL() : msgL(r); }); } };
      } },
    contextMenus: { removeAll: async () => {}, create: (m) => calls.menus.push(m), update: async (id, o) => { calls.updates.push([id, o]); }, onClicked: listen("menu") },
    action: { setBadgeText: async (o) => calls.badges.push(o.text), setTitle: async () => {} },
    scripting: { executeScript: async (o) => {
      calls.scripts.push(o);
      if (deadFrame !== null && (o.target.frameIds || []).includes(deadFrame)) throw new Error("No frame with id");
      if (frames && o.func.name === "pageScan") return frames;
      page.args = o.args || [];
      return [{ frameId: 0, result: vm.runInContext("(" + o.func.toString() + ")(...args)", page) }];
    } },
  };
  let broken = false, fetching = () => {};
  const click = (info) => on.menu({ menuItemId: "lenslate-image", ...info }, { id: 7 });
  const ctx = { chrome: api, console,
    fetch: async (url) => (fetching(), broken) ? Promise.reject(new Error("403")) : ({ blob: async () => ({ arrayBuffer: async () =>
      Uint8Array.from(answers[url] !== undefined ? Buffer.from(url) : bytes).buffer }) }),
    btoa: (s) => Buffer.from(s, "binary").toString("base64"), Uint8Array, String, console };
  vm.createContext(ctx);
  vm.runInContext(src, ctx);
  if (installed && on.installed) on.installed();
  const say = (msg) => new Promise((done) => { if (on.message(msg, {}, done) !== true) done(); });
  return { calls, stored, say, wakesAtStartup: !!on.startup, onFetch: (f) => (fetching = f), failFetch: () => (broken = true), tab: () => say({ cmd: "toggle", tabId: 7 }),
           click };
}

const DONE = "data:image/png;base64,AAAA";
const ok = { ok: true, image: DONE, lines: 2 };
(async () => {
  let s = sandbox({ native: ok });
  await new Promise((r) => setImmediate(r)); // the checkbox is made once its saved state is read
  same(s.calls.menus.map((m) => [m.id, m.contexts]), [["lenslate-image", ["image"]], ["lenslate-original", ["image"]],
       ["lenslate-all", ["page"]], ["lenslate-all-original", ["page"]]]);
  // "show original" is only offered on a translated picture (a data: URL)
  same(s.calls.menus[1].targetUrlPatterns, ["data:image/*"]);

  // the entries are made at every start, once: Firefox forgets them when the version changes, and an extension replaced
  // in its system folder gets no "installed" event (the right-click entries were gone, 2026-12-24)
  s = sandbox({ native: ok, installed: false });
  await new Promise((r) => setImmediate(r));
  assert.strictEqual(s.calls.menus.length, 4);
  assert.ok(s.wakesAtStartup, "nothing starts the extension when the browser starts");

  // other menu entries and clicks without a picture are ignored
  await s.click({ menuItemId: "something-else", srcUrl: "https://x/p.png" });
  await s.click({});
  assert.strictEqual(s.calls.native.length, 0);

  // a click sends the picture (base64) and swaps in the answer, on that picture only; show original undoes it
  let a = el({ src: "https://x/p.png", srcset: "https://x/p.png" }), b = el({ src: "https://x/other.png" });
  s = sandbox({ native: ok, bytes: [1, 2, 3], images: [a, b] });
  await s.click({ srcUrl: "https://x/p.png" });
  same([s.calls.native[0][0], s.calls.native[0][1].type, s.calls.native[0][1].image], ["net.local.lenslate", "translate", "AQID"]);
  assert.strictEqual(a.currentSrc, DONE);
  assert.strictEqual(b.src, "https://x/other.png");
  await s.click({ menuItemId: "lenslate-original", srcUrl: DONE });
  same(a.a, { src: "https://x/p.png", srcset: "https://x/p.png" });

  // <picture>: its <source> would win over the swapped src, and comes back with the original
  const source = el({ srcset: "https://x/p.webp" });
  a = el({ src: "https://x/p.png" }, { tagName: "PICTURE", sources: [source], querySelectorAll() { return this.sources; } });
  s = sandbox({ native: ok, images: [a] });
  await s.click({ srcUrl: "https://x/p.webp" });
  assert.strictEqual(a.currentSrc, DONE);
  await s.click({ menuItemId: "lenslate-original", srcUrl: DONE });
  assert.strictEqual(a.currentSrc, "https://x/p.webp");

  // a picture with no text is left alone
  a = el({ src: "https://x/p.png" });
  s = sandbox({ native: { ok: true, image: DONE, lines: 0 }, images: [a] });
  await s.click({ srcUrl: "https://x/p.png" });
  assert.strictEqual(a.src, "https://x/p.png");

  // a host that says no is shown to the user
  s = sandbox({ native: { ok: false, error: "no picture" } });
  await s.click({ srcUrl: "https://x/p.png" });
  same(s.calls.alerts, ["lenslate: no picture"]);

  // no host installed: a hint, not a silent failure
  s = sandbox({ native: new Error("Specified native messaging host not found.") });
  await s.click({ srcUrl: "https://x/p.png" });
  assert.ok(/native-host install/.test(s.calls.alerts[0]));

  // a big picture (over one 0x8000 chunk) is encoded whole
  s = sandbox({ native: ok, bytes: new Array(70000).fill(65) });
  await s.click({ srcUrl: "https://x/big.png" });
  assert.strictEqual(Buffer.from(s.calls.native[0][1].image, "base64").length, 70000);

  // a picture inside a frame (comic readers): the script runs in that frame
  s = sandbox({ native: ok });
  await s.click({ srcUrl: "https://x/p.png", frameId: 42 });
  same(s.calls.scripts[0].target, { tabId: 7, frameIds: [42] });

  // a picture that cannot be fetched is not a set-up problem
  s = sandbox({ native: ok });
  s.failFetch();
  await s.click({ srcUrl: "https://x/p.png" });
  assert.ok(/could not load the picture/.test(s.calls.alerts[0]), s.calls.alerts[0]);

  // toolbar button: every big picture, over ONE connection (the models load once); icons are skipped,
  // a picture that fails or has no text does not stop the rest
  const u = (n) => "https://x/" + n + ".png";
  const imgs = ["one", "icon", "bad", "empty", "two"].map((n) => el({ src: u(n) }));
  imgs[1].naturalWidth = imgs[1].naturalHeight = 16;
  s = sandbox({ images: imgs, answers: { [u("one")]: ok, [u("bad")]: { ok: false, error: "nope" },
    [u("empty")]: { ok: true, image: DONE, lines: 0 }, [u("two")]: ok, [u("icon")]: ok } });
  await s.tab();
  assert.strictEqual(s.calls.ports, 1);
  assert.strictEqual(s.calls.closed, 1);
  assert.strictEqual(s.calls.native.length, 4);
  same(imgs.map((i) => i.src), [DONE, u("icon"), u("bad"), u("empty"), DONE]);
  // the badge is the number of pictures left: Firefox only fits about four characters
  same(s.calls.badges, ["4", "3", "2", "1", ""]);

  // the button again: all originals back, nothing is translated
  await s.tab();
  same(imgs.map((i) => i.src), ["one", "icon", "bad", "empty", "two"].map(u));
  assert.strictEqual(s.calls.ports, 1);

  // and on again: from the page's cache, pictures without text included; only the one that failed is asked again
  await s.tab();
  same(imgs.map((i) => i.src), [DONE, u("icon"), u("bad"), u("empty"), DONE]);
  same(s.calls.native.slice(4).map((c) => Buffer.from(c[1].image, "base64").toString()), [u("bad")]);
  await s.tab();

  // the same two things from the page's right-click menu
  await s.click({ menuItemId: "lenslate-all" });
  assert.strictEqual(imgs[0].src, DONE);
  await s.click({ menuItemId: "lenslate-all-original" });
  assert.strictEqual(imgs[0].src, u("one"));

  // a wide, short banner is a picture too
  a = el({ src: u("one") }); a.naturalWidth = 900; a.naturalHeight = 50;
  s = sandbox({ images: [a], answers: { [u("one")]: ok } });
  await s.tab();
  assert.strictEqual(a.src, DONE);

  // one picture from the menu: translate, show original, translate again asks lenslate once
  a = el({ src: "https://x/p.png" });
  s = sandbox({ native: ok, images: [a] });
  await s.click({ srcUrl: "https://x/p.png" });
  await s.click({ menuItemId: "lenslate-original", srcUrl: DONE });
  await s.click({ srcUrl: "https://x/p.png" });
  assert.strictEqual(a.src, DONE);
  assert.strictEqual(s.calls.native.length, 1);

  // a second press while it runs stops it
  s = sandbox({ images: ["one", "two"].map((n) => el({ src: u(n) })), answers: { [u("one")]: ok, [u("two")]: ok } });
  const running = s.tab();
  await s.tab();
  await running;
  assert.ok(s.calls.native.length < 2, "kept going after being stopped");

  // lenslate not there (the connection drops): one message, not one per picture, and it stops
  s = sandbox({ images: ["one", "two"].map((n) => el({ src: u(n) })), answers: { [u("one")]: "die", [u("two")]: ok } });
  await s.tab();
  assert.strictEqual(s.calls.native.length, 1);
  assert.strictEqual(s.calls.alerts.length, 1);
  assert.ok(/native-host install/.test(s.calls.alerts[0]));
  // a reader that reuses one <img> for every page: the next page is not "translated", and no restore may touch it
  a = el({ src: u("one") });
  s = sandbox({ images: [a], answers: { [u("one")]: ok, [u("two")]: ok } });
  await s.tab();
  a.src = u("two");
  await s.click({ menuItemId: "lenslate-all-original" });
  assert.strictEqual(a.src, u("two"));
  await s.tab();
  assert.strictEqual(a.src, DONE);
  await s.tab();
  assert.strictEqual(a.src, u("two"));

  // "show all originals" while a picture is being translated: its late answer is not put on the page
  a = el({ src: u("one") });
  s = sandbox({ images: [a], answers: { [u("one")]: ok }, during: (click) => click({ menuItemId: "lenslate-all-original" }) });
  await s.tab();
  assert.strictEqual(a.src, u("one"));

  // a frame that went away (an ad) does not end the batch
  const two = [el({ src: u("one") }), el({ src: u("two") })];
  s = sandbox({ images: two, answers: { [u("one")]: ok, [u("two")]: ok }, deadFrame: 9,
                frames: [{ frameId: 9, result: { translated: 0, urls: [u("one")] } }, { frameId: 0, result: { translated: 0, urls: [u("two")] } }] });
  await s.click({ menuItemId: "lenslate-all" });
  assert.strictEqual(two[1].src, DONE);

  // pictures embedded as data: URLs can still be translated
  s = sandbox({ native: ok });
  await new Promise((r) => setImmediate(r)); // menus are made after the old ones are removed
  assert.ok(s.calls.menus[0].targetUrlPatterns.includes("data:image/*"));
  // the popup's settings go to lenslate with each picture; with none set, nothing is added
  s = sandbox({ native: ok });
  await s.click({ srcUrl: "https://x/p.png" });
  same(Object.keys(s.calls.native[0][1]).sort(), ["id", "image", "type"]);
  const set = { translator: "mt", reading: "accurate", language: "Spanish", sources: "ja", style: "erase", minSize: 100 };
  s = sandbox({ native: ok, settings: { ...set, keep: true } });
  await s.click({ srcUrl: "https://x/p.png" });
  same(s.calls.native[0][1].options, { reading: "accurate", translator: "mt", language: "Spanish", sources: "ja", inpaint: true });
  assert.strictEqual(s.calls.native[0][1].keep, true);

  // the minimum size is the popup's
  a = el({ src: u("one") }); a.naturalWidth = a.naturalHeight = 90;
  s = sandbox({ settings: { minSize: 100 }, images: [a], answers: { [u("one")]: ok } });
  await s.tab();
  assert.strictEqual(s.calls.native.length, 0);

  // another translator is another translation: the cache does not answer for it
  s = sandbox({ images: [el({ src: u("one") })], answers: { [u("one")]: ok } });
  await s.tab(); await s.tab();
  s.stored.settings = { translator: "mt" };
  await s.tab();
  assert.strictEqual(s.calls.native.length, 2);

  // ticking debug after a page was translated: the cache must not swallow the pictures to keep
  s = sandbox({ images: [el({ src: u("one") })], answers: { [u("one")]: ok } });
  await s.tab(); await s.tab();
  s.stored.settings = { keep: true };
  await s.tab();
  assert.deepStrictEqual(s.calls.native.map((c) => !!c[1].keep), [false, true]);

  // "no text" is remembered for whole-page runs only: asking for that one picture again asks lenslate again
  s = sandbox({ native: { ok: true, image: DONE, lines: 0 }, images: [el({ src: "https://x/p.png" })] });
  await s.click({ srcUrl: "https://x/p.png" });
  await s.click({ srcUrl: "https://x/p.png" });
  assert.strictEqual(s.calls.native.length, 2);

  // the popup asks what state the tab is in
  s = sandbox({ images: [el({ src: u("one") })], answers: { [u("one")]: ok } });
  same(await s.say({ cmd: "state", tabId: 7 }), { running: false, translated: false });
  await s.tab();
  same(await s.say({ cmd: "state", tabId: 7 }), { running: false, translated: true });
  // a setting changed while a picture is on its way: what is sent and what it is cached as are the same settings
  s = sandbox({ images: [el({ src: u("one") })], answers: { [u("one")]: ok } });
  const get = s.stored;
  get.settings = { translator: "sugoi" };
  s.onFetch(() => { get.settings = { translator: "mt" }; });
  await s.tab(); await s.tab();
  s.onFetch(() => {});
  await s.tab();
  same(s.calls.native.map((c) => c[1].options.translator), ["sugoi", "mt"]);
  console.log("background.js: all checks passed");
})().catch((e) => { console.error(e); process.exit(1); });
