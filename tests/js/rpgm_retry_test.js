// Runs hooks/rpgm/Lenslate.js against a mocked RPG Maker: a line lenslate has no translation for yet is not asked
// for again on every redraw (review finding 28). Exit code 0 = all passed.
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(__dirname + "/../../hooks/rpgm/Lenslate.js", "utf8")
  .replace("__LENSLATE_GAME__", "g").replace("__LENSLATE_PORT__", "1").replace("__LENSLATE_SRC__", "[\\u3040-\\u30ff]");

let now = 1000000, asked = 0, answer = null;
function Message() {}
Message.prototype.allText = function () { return ""; };
Message.prototype.setChoices = function () {};
function Win() {}
Win.prototype.drawText = function (text) { this.drawn = text; };
Win.prototype.drawTextEx = function () {};
function Request() {}
Request.prototype.open = function (method) { this.method = method; };
Request.prototype.setRequestHeader = function () {};
Request.prototype.send = function () {
  asked++;
  this.status = this.method === "GET" && answer === null ? 500 : 200;
  this.responseText = this.method === "GET" ? answer : JSON.stringify({ out: [answer] });
};
const ctx = { Game_Message: Message, Window_Base: Win, XMLHttpRequest: Request, DataManager: { onLoad() {} }, console,
              Date: { now: () => now } };
ctx.window = ctx;
vm.createContext(ctx);
vm.runInContext(src, ctx);

const win = new Win();
for (let i = 0; i < 60; i++) win.drawText("てすと");     // one second of a HUD
assert.strictEqual(asked, 1, "asked " + asked + " times in one second");
assert.strictEqual(win.drawn, "てすと");
now += 11000;
answer = "test";
win.drawText("てすと");
assert.strictEqual(win.drawn, "test");
assert.strictEqual(asked, 2);

// the same for a choice the translator fails on: the game is not stopped for it again at once
asked = 0; answer = null;
vm.runInContext("Game_Message.prototype.setChoices.call(new Game_Message(), ['ばつ'])", ctx);
const first = asked;
vm.runInContext("Game_Message.prototype.setChoices.call(new Game_Message(), ['ばつ'])", ctx);
assert.strictEqual(asked, first, "a failing line was asked for again at once");
console.log("ok");
