// Right-click a picture -> "Translate this picture with lenslate". The picture goes to lenslate on this PC through
// native messaging (the host `net.local.lenslate`, see `lenslate native-host install`); the translated copy replaces
// the picture on the page. lenslate itself makes no network request.
const HOST = "net.local.lenslate";
const api = typeof browser !== "undefined" ? browser : chrome;

api.runtime.onInstalled.addListener(() => {
  api.contextMenus.create({ id: "lenslate-image", title: "Translate this picture with lenslate", contexts: ["image"] });
});

async function toBase64(url) {
  const blob = await (await fetch(url)).blob();
  const bytes = new Uint8Array(await blob.arrayBuffer());
  let s = "";
  for (let i = 0; i < bytes.length; i += 0x8000) s += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(s);
}

api.contextMenus.onClicked.addListener(async (info, tab) => {
  if (info.menuItemId !== "lenslate-image" || !info.srcUrl) return;
  // the frame the picture is in (comic readers often show theirs in one)
  const target = info.frameId ? { tabId: tab.id, frameIds: [info.frameId] } : { tabId: tab.id };
  const show = (message) => api.scripting.executeScript({ target, func: (m) => alert(m), args: [message] });
  let image;
  try {
    image = await toBase64(info.srcUrl);
  } catch (e) {
    return show("lenslate: could not load the picture from the page. " + e);
  }
  try {
    const answer = await api.runtime.sendNativeMessage(HOST, { id: 1, type: "translate", image });
    if (!answer || !answer.ok) return show("lenslate: " + ((answer && answer.error) || "no answer"));
    await api.scripting.executeScript({
      target,
      func: (src, data) => {
        for (const img of document.images) {
          if (img.currentSrc === src || img.src === src) { img.removeAttribute("srcset"); img.src = data; }
        }
      },
      args: [info.srcUrl, answer.image],
    });
  } catch (e) {
    show("lenslate is not set up for this browser (run: lenslate native-host install). " + e);
  }
});
