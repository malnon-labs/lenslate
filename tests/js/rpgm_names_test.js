// Runs hooks/rpgm/Lenslate.js against a mocked RPG Maker: the game copies an actor's name, nickname and profile from
// its database into the save file, so the database keeps the original and only what is shown is translated.
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(__dirname + "/../../hooks/rpgm/Lenslate.js", "utf8")
  .replace("__LENSLATE_GAME__", "g").replace("__LENSLATE_PORT__", "1").replace("__LENSLATE_SRC__", "[\\u3040-\\u30ff]");

const EN = {"はると": "Haruto", "ゆうしゃ": "Hero", "むらのこ": "A village child", "やくそう": "Herb"};
function Message() {}
Message.prototype.allText = function () { return ""; };
Message.prototype.setChoices = function () {};
function Win() {}
Win.prototype.drawText = function () {};
Win.prototype.drawTextEx = function () {};
function Actor() {}
Actor.prototype.setup = function (data) { this._name = data.name; this._nickname = data.nickname; this._profile = data.profile; };
Actor.prototype.name = function () { return this._name; };
Actor.prototype.nickname = function () { return this._nickname; };
Actor.prototype.profile = function () { return this._profile; };
function NameEdit() {}
NameEdit.prototype.setup = function (actor) {
  this._maxLength = 8;
  this._name = this._defaultName = actor.name().slice(0, this._maxLength);
};
NameEdit.prototype.refresh = function () {};
function Request() {}
Request.prototype.open = function (method) { this.method = method; };
Request.prototype.setRequestHeader = function () {};
Request.prototype.send = function (body) {
  this.status = 200;
  this.responseText = JSON.stringify({ out: JSON.parse(body).items.map((i) => EN[i.text] || null) });
};
const ctx = { Game_Message: Message, Window_Base: Win, Game_Actor: Actor, Window_NameEdit: NameEdit,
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
assert.strictEqual(JSON.stringify(actor), JSON.stringify({ _name: "はると", _nickname: "ゆうしゃ", _profile: "むらのこ" }),
                   "the save file got translated text");
assert.deepStrictEqual([actor.name(), actor.nickname(), actor.profile()], ["Haruto", "Hero", "A village child"]);
actor._name = "Rin";                                          // a name the player chose
assert.strictEqual(actor.name(), "Rin");
actor._name = "はると";
const edit = new NameEdit();
edit.setup(actor);                                            // accepting the offered name must not save the translation
assert.strictEqual(edit._name, "はると");
assert.strictEqual(edit._defaultName, "はると");
console.log("ok");
