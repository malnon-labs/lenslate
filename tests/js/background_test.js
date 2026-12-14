// Runs browser-extension/background.js against a mocked extension API (no browser needed). Exit code 0 = all passed.
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(__dirname + "/../../browser-extension/background.js", "utf8");
const same = (a, b, m) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b), m);

function sandbox({ native, bytes }) {
  const calls = { scripts: [], native: [], menus: [] };
  let onClicked, onInstalled;
  const api = {
    runtime: { onInstalled: { addListener: (f) => (onInstalled = f) },
               sendNativeMessage: async (host, msg) => { calls.native.push([host, msg]); if (native instanceof Error) throw native; return native; } },
    contextMenus: { create: (m) => calls.menus.push(m), onClicked: { addListener: (f) => (onClicked = f) } },
    scripting: { executeScript: async (o) => { calls.scripts.push(o); } },
  };
  let broken = false;
  const ctx = { chrome: api, fetch: async () => broken ? Promise.reject(new Error("403")) : ({ blob: async () => ({ arrayBuffer: async () => Uint8Array.from(bytes).buffer }) }),
                btoa: (s) => Buffer.from(s, "binary").toString("base64"), Uint8Array, String, console };
  vm.createContext(ctx);
  vm.runInContext(src, ctx);
  return { calls, failFetch: () => (broken = true), click: (info) => onClicked(info, { id: 7 }), install: () => onInstalled() };
}

(async () => {
  // the menu entry is made for images only
  let s = sandbox({ native: { ok: true, image: "data:image/png;base64,AAAA" }, bytes: [1, 2, 3] });
  s.install();
  same(s.calls.menus.map((m) => [m.id, m.contexts]), [["lenslate-image", ["image"]]]);

  // other menu entries and clicks without a picture are ignored
  await s.click({ menuItemId: "something-else", srcUrl: "https://x/p.png" });
  await s.click({ menuItemId: "lenslate-image" });
  assert.strictEqual(s.calls.native.length, 0);

  // a click sends the picture (base64) to the host...
  await s.click({ menuItemId: "lenslate-image", srcUrl: "https://x/p.png" });
  assert.strictEqual(s.calls.native.length, 1);
  assert.strictEqual(s.calls.native[0][0], "net.local.lenslate");
  same([s.calls.native[0][1].type, s.calls.native[0][1].image], ["translate", "AQID"]);
  // ... and swaps the translated copy into that picture on the page, and only that one
  const swap = s.calls.scripts[0];
  same(swap.args, ["https://x/p.png", "data:image/png;base64,AAAA"]);
  const mk = (url) => ({ currentSrc: url, src: url, srcset: "x 2x", removeAttribute(n) { this[n] = null; } });
  const page = [mk("https://x/p.png"), mk("https://x/other.png")];
  vm.runInNewContext("(" + swap.func.toString() + ")(...args)", { document: { images: page }, args: swap.args });
  assert.strictEqual(page[0].src, "data:image/png;base64,AAAA");
  assert.strictEqual(page[0].srcset, null);
  assert.strictEqual(page[1].src, "https://x/other.png");

  // a host that says no is shown to the user, and the picture is left alone
  s = sandbox({ native: { ok: false, error: "no picture" }, bytes: [1] });
  await s.click({ menuItemId: "lenslate-image", srcUrl: "https://x/p.png" });
  assert.strictEqual(s.calls.scripts.length, 1);
  same(s.calls.scripts[0].args, ["lenslate: no picture"]);

  // no host installed: a hint, not a silent failure
  s = sandbox({ native: new Error("Specified native messaging host not found."), bytes: [1] });
  await s.click({ menuItemId: "lenslate-image", srcUrl: "https://x/p.png" });
  assert.ok(/native-host install/.test(s.calls.scripts[0].args[0]));

  // a big picture (over one 0x8000 chunk) is encoded whole
  s = sandbox({ native: { ok: true, image: "data:," }, bytes: new Array(70000).fill(65) });
  await s.click({ menuItemId: "lenslate-image", srcUrl: "https://x/big.png" });
  assert.strictEqual(Buffer.from(s.calls.native[0][1].image, "base64").length, 70000);
  // a picture inside a frame (comic readers): the script runs in that frame (review finding 49)
  s = sandbox({ native: { ok: true, image: "data:," }, bytes: [1] });
  await s.click({ menuItemId: "lenslate-image", srcUrl: "https://x/p.png", frameId: 42 });
  same(s.calls.scripts[0].target, { tabId: 7, frameIds: [42] });

  // a picture that cannot be fetched is not a set-up problem
  s = sandbox({ native: { ok: true }, bytes: [1] });
  s.failFetch();
  await s.click({ menuItemId: "lenslate-image", srcUrl: "https://x/p.png" });
  assert.ok(/could not load the picture/.test(s.calls.scripts[0].args[0]), s.calls.scripts[0].args[0]);
  console.log("background.js: all checks passed");
})().catch((e) => { console.error(e); process.exit(1); });
