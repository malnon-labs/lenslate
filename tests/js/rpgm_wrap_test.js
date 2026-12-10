// Runs hooks/rpgm/Lenslate.js against a mocked RPG Maker (no game needed): how a translated message is wrapped.
// Exit code 0 = all passed.
const fs = require("fs"), vm = require("vm"), assert = require("assert");
const src = fs.readFileSync(__dirname + "/../../hooks/rpgm/Lenslate.js", "utf8")
  .replace("__LENSLATE_GAME__", "g").replace("__LENSLATE_PORT__", "1").replace("__LENSLATE_SRC__", "[\\u3040-\\u30ff]");

// every character is 20 px wide and the message window takes 200 px: ten characters a line
function shown(translation, raw = "てすと") {
  function Message() {}
  Message.prototype.allText = function () { return raw; };
  Message.prototype.setChoices = function () {};
  function Win() {}
  Win.prototype.standardPadding = () => 12;
  Win.prototype.standardFontSize = () => 12;        // too small to be shrunk further
  Win.prototype.drawText = Win.prototype.drawTextEx = function () {};
  function Bitmap() {}
  Bitmap.prototype.measureTextWidth = (t) => 20 * [...t].length;
  function Request() {}
  Request.prototype.open = Request.prototype.setRequestHeader = function () {};
  Request.prototype.send = function () { this.status = 200; this.responseText = translation; };
  const ctx = { Game_Message: Message, Window_Base: Win, Bitmap, XMLHttpRequest: Request, Graphics: { boxWidth: 232 },
                $gameMessage: { faceName: () => "" }, DataManager: { onLoad() {} }, console };
  ctx.window = ctx;
  vm.createContext(ctx);
  vm.runInContext(src, ctx);
  return new Message().allText().split("\n");
}
const same = (a, b) => assert.strictEqual(JSON.stringify(a), JSON.stringify(b));

// Latin text breaks at spaces
same(shown("one two three four"), ["one two", "three four"]);
// Chinese has no spaces: it breaks between characters
same(shown("一二三四五六七八九十甲乙丙丁戊"), ["一二三四五六七八九十", "甲乙丙丁戊"]);
// a line does not start with punctuation
same(shown("一二三四五六七八九十。甲乙"), ["一二三四五六七八九", "十。甲乙"]);
// the game's own line breaks are joined without a space between Chinese characters, with one between words
same(shown("这是一个很长很长很长很长的第一行\n第二行"), ["这是一个很长很长很长", "很长的第一行第二行"]);
same(shown("a very long first line of the text\nend").join(" "), "a very long first line of the text end");
// escape codes stay with the character after them
assert.ok(shown("\\C[2]一二三").join("").startsWith("\\C[2]一"));
// Latin words inside Chinese are not cut, and keep their spaces
same(shown("你好 Harold 你好"), ["你好 Harold", "你好"]);
// spaces in front of a line (centred text) stay; a wrapped line does not start with one
same(shown("     one two three"), ["     one", "two three"]);
console.log("ok");
