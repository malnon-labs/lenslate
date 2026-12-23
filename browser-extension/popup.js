// The toolbar button's popup: the big button talks to background.js, the fields are saved as they change and
// background.js reads them for every picture. An empty field means "same as lenslate".
const api = typeof browser !== "undefined" ? browser : chrome;
const $ = (id) => document.getElementById(id);
const chips = [...document.querySelectorAll("#sources input")];
const fields = ["language", "reading", "translator", "style"];
let settings = {}, tabId = null, state = {};

// Korean and Russian each have their own reader model: they can be combined with English only. Spanish and Portuguese
// have the same letters as English: chosen alone (lenslate's langs.together)
function exclude(box) {
  const own = ["ko", "ru"], alone = ["es", "pt"];
  const clash = (a, b) => alone.includes(a) || alone.includes(b) || (own.includes(a) && b !== "en") || (own.includes(b) && a !== "en");
  if (!box.checked) return;
  for (const c of chips) if (c !== box && clash(box.value, c.value)) c.checked = false;
}

function save() {
  for (const k of fields) settings[k] = $(k).value;
  settings.sources = chips.filter((c) => c.checked).map((c) => c.value).join(",");
  settings.minSize = Number($("minSize").value);
  settings.keep = $("keep").checked;
  api.storage.local.set({ settings });
  hint();
}

let current = {};
function hint() {
  const names = chips.filter((c) => (current.sources || "").split(",").includes(c.value)).map((c) => c.nextElementSibling.textContent);
  $("sources-hint").textContent = settings.sources ? "" : "None picked: same as lenslate" + (names.length ? " (" + names.join(", ") + ")" : "");
}

function paint() {
  $("go").disabled = false;
  $("go").textContent = state.running ? "Stop" : state.translated ? "Show originals" : "Translate pictures";
}

async function refresh() {
  state = (await api.runtime.sendMessage({ cmd: "state", tabId })) || {};
  paint();
}

async function start() {
  settings = (await api.storage.local.get("settings")).settings || {};
  for (const k of fields) $(k).value = settings[k] || "";
  for (const c of chips) c.checked = (settings.sources || "").split(",").includes(c.value);
  $("minSize").value = String(settings.minSize || 32);
  $("keep").checked = !!settings.keep;
  document.addEventListener("change", (e) => {
    if (chips.includes(e.target)) exclude(e.target);
    save();
  });
  hint();

  const [tab] = await api.tabs.query({ active: true, currentWindow: true });
  tabId = tab.id;
  try { $("host").textContent = new URL(tab.url).hostname; } catch (e) { /* no address to show */ }
  $("go").addEventListener("click", () => {
    api.runtime.sendMessage({ cmd: "toggle", tabId }).then(refresh);
    setTimeout(refresh, 300);
  });
  refresh();
  setInterval(refresh, 1000);

  try {
    const answer = await api.runtime.sendNativeMessage("net.local.lenslate", { type: "info" });
    if (!answer || !answer.ok) throw new Error((answer && answer.error) || "no answer");
    current = answer.current;
    for (const k of ["language", "reading", "translator"]) {
      const named = [...$(k).options].find((o) => o.value === current[k] || (!o.getAttribute("value") && false));
      const label = named ? named.textContent.replace(/ \(.*\)$/, "") : current[k];
      $(k).options[0].textContent = "Same as lenslate (" + label + ")";
    }
    hint();
  } catch (e) {
    $("error").hidden = false;
    $("error").textContent = "Can't reach lenslate. Run: lenslate native-host install";
  }
}
start();
