// Right-click a picture -> "Translate this picture with lenslate"; the toolbar button does every picture on the page.
// Pictures go to lenslate on this PC through native messaging (the host `net.local.lenslate`, see
// `lenslate native-host install`); the translated copy replaces the picture on the page, and "Show original" puts it
// back. lenslate itself makes no network request.
const HOST = "net.local.lenslate";
const api = typeof browser !== "undefined" ? browser : chrome;
const NOT_SET_UP = "lenslate is not set up for this browser (run: lenslate native-host install). ";

api.runtime.onInstalled.addListener(() => {
  const menu = (id, title, contexts, more) => api.contextMenus.create({ id, title, contexts, ...more });
  menu("lenslate-image", "Translate this picture with lenslate", ["image"],
       { targetUrlPatterns: ["http://*/*", "https://*/*", "file:///*", "data:image/*"] });
  // a translated picture is a data: URL
  menu("lenslate-original", "Show original picture", ["image"], { targetUrlPatterns: ["data:image/*"] });
  menu("lenslate-all", "Translate all pictures on this page", ["page"]);
  menu("lenslate-all-original", "Show all original pictures", ["page"]);
  api.storage.local.get("keep").then(({ keep }) =>
    menu("lenslate-debug", "Debug: keep before/after pictures", ["action"], { type: "checkbox", checked: !!keep }));
});

async function toBase64(url) {
  const blob = await (await fetch(url)).blob();
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

const request = async (image) =>
  ({ type: "translate", image, ...((await api.storage.local.get("keep")).keep ? { keep: true } : {}) });

// ---- these run in the page, so each must be self-contained
function pageSwap(src, data) {
  for (const img of document.images) {
    if (img.currentSrc !== src && img.src !== src) continue;
    if (img.src === data) continue;
    // in a <picture>, a <source> would win over the new src
    const pic = img.parentElement && img.parentElement.tagName === "PICTURE" ? img.parentElement : null;
    const els = [img, ...(pic ? pic.querySelectorAll("source") : [])];
    img.setAttribute("data-lenslate-original",
                     JSON.stringify([img.getAttribute("src"), els.map((e) => e.getAttribute("srcset")), data]));
    for (const e of els) e.removeAttribute("srcset");
    img.src = data;
  }
}

function pageRestore(shown) {
  for (const img of document.images) {
    if (!img.hasAttribute("data-lenslate-original") || (shown && img.src !== shown)) continue;
    const [src, sets, ours] = JSON.parse(img.getAttribute("data-lenslate-original"));
    // the page has put another picture in this <img> since (a reader's next page): it is not ours to undo
    if (img.src !== ours) { img.removeAttribute("data-lenslate-original"); continue; }
    const pic = img.parentElement && img.parentElement.tagName === "PICTURE" ? img.parentElement : null;
    [img, ...(pic ? pic.querySelectorAll("source") : [])].forEach((e, i) => { if (sets[i] != null) e.setAttribute("srcset", sets[i]); });
    if (src == null) img.removeAttribute("src"); else img.setAttribute("src", src);
    img.removeAttribute("data-lenslate-original");
  }
}

// translations made on this page, so off and on again is instant; "" = the picture has no text. Gone on reload.
function pageRecall(url) {
  const c = window.lenslateCache;
  return c && c.has(url) ? c.get(url) : null;
}

function pageRemember(url, image) {
  (window.lenslateCache = window.lenslateCache || new Map()).set(url, image);
}

function pageScan() {
  let translated = 0;
  const urls = [];
  for (const img of document.images) {
    const mark = img.getAttribute("data-lenslate-original");
    if (mark && JSON.parse(mark)[2] === img.src) { translated++; continue; }
    const url = img.currentSrc || img.src;
    // icons and tracking pixels are not worth a model run; SVGs cannot be read as pictures
    if (!url || !img.complete || img.naturalWidth < 32 || img.naturalHeight < 32 || /\.svg(\?|$)|^data:image\/svg/i.test(url)) continue;
    if (!urls.includes(url)) urls.push(url);
  }
  return { translated, urls };
}
// ----

const run = (target, func, args = []) => api.scripting.executeScript({ target, func, args });
const show = (target, message) => run(target, (m) => alert(m), [message]);
const frame = (tabId, frameId) => (frameId ? { tabId, frameIds: [frameId] } : { tabId });
// while pictures are being kept for debugging, every one goes to lenslate, which is what saves them
const recall = async (target, url) =>
  (await api.storage.local.get("keep")).keep ? null : (await run(target, pageRecall, [url]))[0].result;

async function translateOne(info, tab) {
  // the frame the picture is in (comic readers often show theirs in one)
  const target = frame(tab.id, info.frameId);
  const known = await recall(target, info.srcUrl);
  if (known) return run(target, pageSwap, [info.srcUrl, known]);
  let image;
  try {
    image = await toBase64(info.srcUrl);
  } catch (e) {
    return show(target, "lenslate: could not load the picture from the page. " + e);
  }
  try {
    const answer = await api.runtime.sendNativeMessage(HOST, { id: 1, ...(await request(image)) });
    if (!answer || !answer.ok) return show(target, "lenslate: " + ((answer && answer.error) || "no answer"));
    await run(target, pageRemember, [info.srcUrl, answer.lines === 0 ? "" : answer.image]);
    if (answer.lines === 0) return show(target, "lenslate: no text found in this picture.");
    await run(target, pageSwap, [info.srcUrl, answer.image]);
  } catch (e) {
    show(target, NOT_SET_UP + e);
  }
}

// one connection for a whole page: a connection is one lenslate process, which loads its models on the first picture
function connect() {
  const port = api.runtime.connectNative(HOST);
  let waiting = null;
  const settle = (how, value) => { const w = waiting; waiting = null; if (w) w[how](value); };
  port.onMessage.addListener((m) => settle(0, m));
  port.onDisconnect.addListener((p) => settle(1, new Error((p && p.error && p.error.message) || "lenslate closed the connection")));
  return {
    ask: async (image) => {
      const msg = await request(image);
      return new Promise((yes, no) => { waiting = [yes, no]; port.postMessage(msg); });
    },
    close: () => port.disconnect(),
  };
}

const jobs = new Map(); // tab id -> { stop }

async function translateAll(tab) {
  const job = { stop: false };
  jobs.set(tab.id, job);
  const badge = (left) => api.action.setBadgeText({ tabId: tab.id, text: left ? String(left) : "" });
  let host = null;
  try {
    const frames = await run({ tabId: tab.id, allFrames: true }, pageScan);
    const todo = frames.flatMap((f) => (f.result ? f.result.urls.map((url) => [f.frameId, url]) : []));
    if (!todo.length || job.stop) return;
    await badge(todo.length);
    for (let i = 0; i < todo.length && !job.stop; i++) {
      const [frameId, url] = todo[i];
      const target = frame(tab.id, frameId);
      // the frame can be gone by now (an ad that reloaded); the other pictures still get done
      const swap = (data) => run(target, pageSwap, [url, data]).catch((e) => console.warn("lenslate:", url, e));
      const known = await recall(target, url).catch(() => null);
      let image = null;
      if (known !== null && known !== undefined) {
        if (known && !job.stop) await swap(known);
      } else try { image = await toBase64(url); } catch (e) { console.warn("lenslate: could not load", url, e); }
      if (job.stop) break;
      if (image !== null) {
        host = host || connect();
        let answer;
        try {
          answer = await host.ask(image);
        } catch (e) {
          host = null;
          await show({ tabId: tab.id }, NOT_SET_UP + e);
          break;
        }
        if (job.stop) break;
        if (answer && answer.ok) {
          const made = answer.lines === 0 ? "" : answer.image;
          await run(target, pageRemember, [url, made]).catch(() => {});
          if (made) await swap(made);
        } else console.warn("lenslate:", url, answer && answer.error);
      }
      if (i + 1 < todo.length) await badge(todo.length - i - 1);
    }
  } finally {
    if (host) host.close();
    jobs.delete(tab.id);
    await badge("");
  }
}

const restoreAll = (tab) => run({ tabId: tab.id, allFrames: true }, pageRestore, [null]);

api.contextMenus.onClicked.addListener(async (info, tab) => {
  switch (info.menuItemId) {
    case "lenslate-debug":
      await api.storage.local.set({ keep: !!info.checked });
      // Firefox flips the tick in memory only; update() is what survives a restart
      return api.contextMenus.update("lenslate-debug", { checked: !!info.checked });
    case "lenslate-image": return info.srcUrl && translateOne(info, tab);
    case "lenslate-original": return info.srcUrl && run(frame(tab.id, info.frameId), pageRestore, [info.srcUrl]);
    case "lenslate-all": return jobs.has(tab.id) || translateAll(tab);
    case "lenslate-all-original":
      if (jobs.has(tab.id)) jobs.get(tab.id).stop = true;
      return restoreAll(tab);
  }
});

// the toolbar button, like a page translator's: translate the page, stop, or go back to the originals
api.action.onClicked.addListener(async (tab) => {
  if (jobs.has(tab.id)) { jobs.get(tab.id).stop = true; return; }
  const job = { stop: false };
  jobs.set(tab.id, job);
  let frames;
  try {
    frames = await run({ tabId: tab.id, allFrames: true }, pageScan);
  } finally {
    jobs.delete(tab.id);
  }
  if (job.stop) return;
  if (frames.some((f) => f.result && f.result.translated)) return restoreAll(tab);
  return translateAll(tab);
});
