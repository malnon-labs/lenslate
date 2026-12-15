// Runs hooks/rpgm/Lenslate.js against a mocked RPG Maker: the game copies an actor's name, nickname and profile from
// its database into the save file and compares names in event conditions, so every value the game reads stays the
// original and only what is drawn is translated. (MV's name-input window reads actor.name() when it is made.)
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const hook = fs.readFileSync(__dirname + "/../../hooks/rpgm/Lenslate.js", "utf8")
  .replace("__LENSLATE_GAME__", "g").replace("__LENSLATE_PORT__", "1");

// kana only, and the default "Translate from: ja, zh, en", where the English translation still counts as source text
for (const scripts of ["[\\u3040-\\u30ff]", "[\\u3040-\\u30ff\\u3400-\\u9fffA-Za-z]"]) run(scripts);

function run(scripts) {
const src = hook.replace("__LENSLATE_SRC__", scripts);

const EN = {"Haruto runs": "Haruto corre", "けってい": "OK", "は": "ha", "はると": "Haruto", "ゆうしゃ": "Hero", "むらのこ": "A village child", "やくそう": "Herb"};
function Message() {}
Message.prototype.allText = function () { return ""; };
Message.prototype.setChoices = function () {};
function Win() {}
Win.prototype.drawText = function (text) { this.drawn = text; };
Win.prototype.drawTextEx = function (text) { this.drawnEx = text; };
Win.prototype.partyMemberName = function () { return ctx.$gameActors.actor(1).name(); };      // \P[n]
Win.prototype.actorName = function (n) { return ctx.$gameActors.actor(n).name(); };    // \N[n] in a message
function Actor() {}
Actor.prototype.setup = function (data) { this._name = data.name; this._nickname = data.nickname; this._profile = data.profile; };
Actor.prototype.name = function () { return this._name; };
Actor.prototype.nickname = function () { return this._nickname; };
Actor.prototype.profile = function () { return this._profile; };
function SpriteName() {}                                      // MZ: the name in the battle status window
SpriteName.prototype.name = function () { return this._battler.name(); };
function NameInput() {}                                        // the keyboard of the name-entry screen
NameInput.prototype = Object.create(Win.prototype);
NameInput.prototype.drawItem = function (i) { this.drawText(i === 1 ? "けってい" : "は"); };
function NameEdit() {}                                         // and the name being typed, a character at a time
NameEdit.prototype = Object.create(Win.prototype);
NameEdit.prototype.drawChar = function () { this.drawText("は"); };
NameEdit.prototype.refresh = function () { this.drawChar(0); };
function Request() {}
Request.prototype.open = function (method) { this.method = method; };
Request.prototype.setRequestHeader = function () {};
const asked = [];
let failing = false, posts = 0;
Request.prototype.send = function (body) {
  posts++;
  asked.push(...JSON.parse(body).items.map((i) => i.text));
  this.status = failing ? 500 : 200;
  this.responseText = JSON.stringify({ out: JSON.parse(body).items.map((i) => EN[i.text] || null) });
};
let clock = 1000;
const ctx = { Date: { now: () => clock }, Game_Message: Message, Window_Base: Win, Game_Actor: Actor, Sprite_Name: SpriteName,
              Window_NameInput: NameInput, Window_NameEdit: NameEdit,
              XMLHttpRequest: Request, DataManager: { onLoad() {} }, console };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(src, ctx);

ctx.$dataActors = [null, { name: "はると", nickname: "ゆうしゃ", profile: "むらのこ" }];
ctx.DataManager.onLoad(ctx.$dataActors);
ctx.$dataItems = [null, { name: "やくそう", description: "" }];
ctx.DataManager.onLoad(ctx.$dataItems);
assert.strictEqual(ctx.$dataItems[1].name, "Herb");          // saves hold item ids only: translated in place

const actor = new Actor();
actor.setup(ctx.$dataActors[1]);
ctx.$gameActors = { actor: () => actor };
const original = ["はると", "ゆうしゃ", "むらのこ"];
assert.deepStrictEqual([actor.name(), actor.nickname(), actor.profile()], original,
                       "what the game saves and compares must stay the original");
const win = new Win();
for (const [value, shown] of [[actor.name(), "Haruto"], [actor.nickname(), "Hero"]]) {
  win.drawText(value);
  assert.strictEqual(win.drawn, shown);                       // translated the first time it is drawn
}
assert.strictEqual(win.actorName(1), "Haruto");               // and where a message names the actor
// the battle log and HUDs build their lines from the name
win.drawTextEx(actor.name() + " attacks!");
assert.strictEqual(win.drawnEx, "Haruto attacks!");
assert.ok(!asked.includes("はると attacks!"), "asked " + asked);      // the Japanese name is never sent along
win.drawText(actor.name() + " runs");      // English left over: translated on, where English is translated
assert.strictEqual(win.drawn, scripts.includes("A-Z") ? "Haruto corre" : "Haruto runs");
win.drawText(actor.name() + "のへや");                        // Japanese left after the name: asked for whole
assert.strictEqual(win.drawn, "はるとのへや");
assert.ok(asked.includes("はるとのへや"));
assert.strictEqual(win.partyMemberName(1), "Haruto");
const sprite = new SpriteName();
sprite._battler = actor;
assert.strictEqual(sprite.name(), "Haruto");
for (const w of [new NameInput(), new NameEdit()]) {          // the characters being picked stay characters
  w.drawn = null;
  if (w.refresh) w.refresh(); else w.drawItem(0);
  assert.strictEqual(w.drawn, "は");
}
const keys = new NameInput();
keys.drawItem(1);
assert.strictEqual(keys.drawn, "OK");                         // its buttons are words: translated
win.drawText("は");
assert.strictEqual(win.drawn, "ha");                          // (elsewhere it is translated as before)
failing = true;                                               // a server answering with an error
sprite._battler = { name: () => "みお" };
posts = 0;
for (let frame = 0; frame < 30; frame++) sprite.name();       // the status window asks every frame
assert.strictEqual(posts, 1, "asked " + posts + " times");
failing = false;
clock += 60000;
sprite._battler = { name: () => "そら" };                      // queued, not ready yet: asked again soon
posts = 0;
sprite.name();
clock += 1500;
sprite.name();
assert.strictEqual(posts, 2, "a queued line waited like a failed one");
actor._name = "Rin";                                          // a name the player chose
assert.strictEqual(win.actorName(1), "Rin");
console.log("ok");
}

// Into Russian, from Japanese and English: the database's lines are in Russian once loaded, and the actor's name in
// Cyrillic must not count as "left untranslated"; a Latin name is a whole word, not a piece of one.
(function () {
  const RU = { "はると": "Харуто", "Al": "Ал", "René": "Рене" };
  const sent = [];
  function Message() {}
  Message.prototype.allText = function () { return ""; };
  Message.prototype.setChoices = function () {};
  function Win() {}
  Win.prototype.drawTextEx = function (text) { this.drawnEx = text; };
  Win.prototype.drawText = function (text) { this.drawn = text; };
  function Request() {}
  Request.prototype.open = function () {};
  Request.prototype.setRequestHeader = function () {};
  Request.prototype.send = function (body) {
    const texts = JSON.parse(body).items.map((i) => i.text);
    sent.push(...texts);
    this.status = 200;
    this.responseText = JSON.stringify({ out: texts.map((t) => RU[t] || null) });
  };
  const ctx = { Game_Message: Message, Window_Base: Win, Game_Actor: function () {},
                XMLHttpRequest: Request, DataManager: { onLoad() {} }, console };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(hook.replace("__LENSLATE_SRC__", "[\\u3040-\\u30ff\\u3400-\\u9fffA-Za-z]"), ctx);
  ctx.$dataActors = [null, { name: "はると", nickname: "", profile: "" }, { name: "Al", nickname: "", profile: "" },
                     { name: "René", nickname: "", profile: "" }];
  ctx.DataManager.onLoad(ctx.$dataActors);
  const win = new Win();
  for (const [line, shown] of [["はるとатакует!", "Харутоатакует!"], ["Al атакует!", "Ал атакует!"], ["René атакует!", "Рене атакует!"]]) {
    sent.length = 0;
    win.drawTextEx(line);
    assert.strictEqual(win.drawnEx, shown);
    assert.ok(!sent.includes(line), "sent " + sent);
  }
  sent.length = 0;
  win.drawText("Also");
  assert.strictEqual(win.drawn, "Also");                      // not "Алso"
  assert.deepStrictEqual(sent, ["Also"]);
  sent.length = 0;
  win.drawText("Alé");                                        // nor of a word going on with an accented letter
  assert.deepStrictEqual(sent, ["Alé"]);
  console.log("ok ru");
})();
