//=============================================================================
// Lenslate.js - live translation for RPG Maker MV / MZ through lenslate (installed by `lenslate hook install`)
//=============================================================================
/*:
 * @target MZ MV
 * @plugindesc Translates the game's text with lenslate running on this computer (nothing leaves the PC).
 * @author lenslate
 * @help
 * Messages, choices, speaker names, item/skill/menu texts and map names are sent to lenslate's local
 * translation server (`lenslate serve`, 127.0.0.1) and shown translated in the game's own windows.
 * Long translations are word-wrapped to fit the message window (and made a little smaller if needed).
 * If lenslate is not running the game simply stays in its original language.
 * Remove with: lenslate hook remove <game folder>
 */
(function () {
  "use strict";
  var GAME = "__LENSLATE_GAME__";
  var BASE = "http://127.0.0.1:__LENSLATE_PORT__/k/__LENSLATE_TOKEN__/g/" + encodeURIComponent(GAME);
  var SRC_RE = new RegExp("__LENSLATE_SRC__");   // scripts of the languages lenslate translates (config sources)
  var memo = {};          // raw text -> translation (this session)
  var later = {};         // raw text -> not asked again before this time (not translated yet, or it failed)
  var QUEUED = 1000;                              // queued, not translated yet: ready in about a second
  var RETRY = 10000;      // a HUD draws every frame, and each request stops the game until it is answered
  var down = 0;           // time until which the server is considered unreachable

  function available() { return Date.now() > down; }

  function request(method, url, body) {
    if (!available()) return null;
    try {
      var x = new XMLHttpRequest();
      x.open(method, url, false);                 // synchronous: the text is needed before it is drawn
      if (body) x.setRequestHeader("Content-Type", "text/plain");   // text/plain: no CORS preflight
      x.send(body || null);
      if (x.status === 200) return x.responseText;
      return null;                                // 500 = could not translate this one
    } catch (e) {
      down = Date.now() + 30000;                  // lenslate not running: stop asking for 30 s
      return null;
    }
  }

  function tr(text, kind) {
    if (!text || !SRC_RE.test(text)) return text;
    var k = kind + "\u0001" + text;
    if (memo[k] !== undefined) return memo[k];
    if (later["now" + k] > Date.now()) return text;
    var out = request("GET", BASE + "/translate?engine=rpgm&kind=" + kind + "&text=" + encodeURIComponent(text));
    if (out !== null) memo[k] = out;
    else later["now" + k] = Date.now() + RETRY;
    return out === null ? text : out;
  }

  // Many texts at once, only what lenslate already has (the rest is translated in the background for next time).
  function trBatch(list, kind) {
    var todo = [], idx = [];
    for (var i = 0; i < list.length; i++) {
      var t = list[i];
      if (t && SRC_RE.test(t) && memo[kind + "\u0001" + t] === undefined && !(later[kind + "\u0001" + t] > Date.now())) { todo.push({text: t, kind: kind}); idx.push(i); }
    }
    if (todo.length) {
      var res = request("POST", BASE + "/batch", JSON.stringify({items: todo, engine: "rpgm", wait: false}));
      if (res) {
        var out = JSON.parse(res).out;
        for (var j = 0; j < out.length; j++) {
          if (out[j] !== null) memo[kind + "\u0001" + todo[j].text] = out[j];
          else later[kind + "\u0001" + todo[j].text] = Date.now() + QUEUED;
        }
      } else {                  // it failed: not asked again every frame (a name in the MZ status window)
        todo.forEach(function (t) { later[kind + "\u0001" + t.text] = Date.now() + RETRY; });
      }
    }
    return list.map(function (t) { var m = memo[kind + "\u0001" + t]; return m === undefined ? t : m; });
  }

  // ---------------------------------------------------------------------------- word wrap for messages
  var measurer = null;
  function measure(text, size) {
    if (!measurer) measurer = new Bitmap(1, 1);
    measurer.fontFace = (typeof $gameSystem !== "undefined" && $gameSystem.mainFontFace) ? $gameSystem.mainFontFace()
                      : (Window_Base.prototype.standardFontFace ? Window_Base.prototype.standardFontFace() : "GameFont");
    measurer.fontSize = size;
    return measurer.measureTextWidth(text.replace(/\\[A-Za-z]+\[[^\]]*\]|\\[A-Za-z{}!.|^$<>]/g, ""));
  }
  function baseSize() {
    if (typeof $gameSystem !== "undefined" && $gameSystem.mainFontSize) return $gameSystem.mainFontSize();   // MZ
    return Window_Base.prototype.standardFontSize ? Window_Base.prototype.standardFontSize() : 28;          // MV
  }
  function wrapWidth() {
    var w = Graphics.boxWidth - 2 * (Window_Base.prototype.standardPadding ? Window_Base.prototype.standardPadding() : 12) - 8;
    if ($gameMessage.faceName && $gameMessage.faceName() !== "") w -= 168;   // text starts right of the face (MV and MZ)
    return w;
  }
  // Chinese and Japanese have no spaces: a line may break between any two of their characters
  var WIDE = "\\u3000-\\u303f\\u3040-\\u30ff\\u3400-\\u4dbf\\u4e00-\\u9fff\\uf900-\\ufaff\\uff00-\\uffef";
  var CODE = "\\\\[A-Za-z]+\\[[^\\]]*\\]|\\\\[A-Za-z{}!.|^$<>]";
  // one piece that must stay together: a wide character (with the escape codes before it), or a word
  var PIECE = new RegExp("( *)((?:" + CODE + ")*[" + WIDE + "]|(?:" + CODE + "|[^ \\\\" + WIDE + "]|\\\\)+)", "g");
  var WIDE_END = new RegExp("[" + WIDE + "]$"), WIDE_START = new RegExp("^[" + WIDE + "]");
  var NOT_FIRST = new RegExp("^(?:" + CODE + ")*[、。，．！？」』）】》〉：；…・ー]");   // never starts a line

  function joined(pieces) {
    return pieces.map(function (p) { return p.space + p.text; }).join("");
  }
  function wrapLines(text, size, width) {
    var out = [];
    text.split("\n").forEach(function (line) {
      var cur = [], m;
      PIECE.lastIndex = 0;
      while ((m = PIECE.exec(line)) !== null) {
        var piece = {space: m[1], text: m[2]};
        if (cur.length && measure(joined(cur.concat([piece])), size) > width) {
          // punctuation takes the character before it along to the new line
          var carry = (NOT_FIRST.test(piece.text) && cur.length > 1) ? [cur.pop()] : [];
          out.push(joined(cur));
          cur = carry.concat([piece]);
          cur[0] = {space: "", text: cur[0].text};     // the space it broke at
        } else cur.push(piece);
      }
      out.push(joined(cur));
    });
    return out;
  }
  function wrapMessage(text) {
    var lines = text.split("\n"), head = "";
    // MV speaker line (translated separately by lenslate): keep it as the first line
    if (lines.length > 1 && measure(lines[0], baseSize()) < wrapWidth() / 2) { head = lines.shift() + "\n"; }
    var body = lines.reduce(function (all, line) {     // no space between two Chinese or Japanese characters
          return all + (WIDE_END.test(all) && WIDE_START.test(line) ? "" : " ") + line;
        }), size = baseSize(), width = wrapWidth(), maxLines = head ? 3 : 4;
    var wrapped = wrapLines(body, size, width), shrink = "";
    for (var step = 1; step <= 2 && wrapped.length > maxLines && size - 12 >= 16; step++) {   // \} = 12 px smaller
      shrink += "\\}"; size -= 12;
      wrapped = wrapLines(body, size, width);
    }
    return head + shrink + wrapped.join("\n");
  }

  // ------------------------------------------------------------------------------------------ messages
  var _allText = Game_Message.prototype.allText;
  Game_Message.prototype.allText = function () {
    var raw = _allText.call(this);
    if (this._lenslateRaw === raw) return this._lenslateOut;
    var out = tr(raw, "message");
    if (out !== raw) out = wrapMessage(out);
    this._lenslateRaw = raw; this._lenslateOut = out;
    return out;
  };

  var _setChoices = Game_Message.prototype.setChoices;
  Game_Message.prototype.setChoices = function (choices, defaultType, cancelType) {
    _setChoices.call(this, trBatch(choices, "choice").map(function (c, i) {
      return c === choices[i] ? tr(c, "choice") : c;
    }), defaultType, cancelType);
  };

  if (Game_Message.prototype.setSpeakerName) {   // MZ name box
    var _setSpeaker = Game_Message.prototype.setSpeakerName;
    Game_Message.prototype.setSpeakerName = function (name) { _setSpeaker.call(this, tr(name, "name")); };
  }

  // ------------------------------------------------- any other single-line text (HUDs, custom plugin windows)
  // Only translations lenslate already has are used (no waiting while the game draws); new texts are queued and
  // appear the next time that window is drawn.
  var NOT_LATIN = /[\u0400-\u04ff\u1100-\u11ff\u3040-\u30ff\u3400-\u9fff\uac00-\ud7af\uff66-\uff9f]/;
  var LATIN = "A-Za-z0-9_\\u00c0-\\u024f";        // what a Latin word is made of, accented letters too
  var actorValues = [];     // the database's actor names and nicknames: the game builds lines from them

  // "はると" + " attacks!" -> "Haruto attacks!"; unchanged when Japanese (or another source in a non-Latin script)
  // is left. What counts is the line without the names: into Russian or Korean the names themselves are not Latin.
  // English left over where English is translated too is asked for on its own, the name already in place.
  function named(text) {
    var out = text, rest = text;
    actorValues.forEach(function (v) {
      var name = v.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");       // a Latin name is a whole word: not the "Al" of "Also"
      // (\b knows ASCII letters only, so "René" would never match)
      var find = new RegExp(NOT_LATIN.test(v) ? "()" + name : "(^|[^" + LATIN + "])" + name + "(?![" + LATIN + "])", "g");
      if (rest.search(find) < 0) return;
      var shownAs = trBatch([v], "text")[0];
      out = out.replace(find, function (_, before) { return before + shownAs; });
      rest = rest.replace(find, "$1\u0002");
    });
    if (out === text) return text;
    if (!SRC_RE.test(rest)) return out;
    return NOT_LATIN.test(rest) ? text : trBatch([out], "text")[0];
  }
  var picking = 0;          // > 0 while the name-entry screen draws its characters: those stay characters
  function shown(text) {
    // (on the name-entry screen only single characters are left alone: its buttons are words)
    if (typeof text !== "string" || (picking && text.length === 1) || !SRC_RE.test(text)) return text;
    if (memo["text\u0001" + text] !== undefined) return memo["text\u0001" + text];
    var out = named(text);
    return out !== text ? out : trBatch([text], "text")[0];
  }
  [[window.Window_NameInput, ["refresh", "drawItem"]], [window.Window_NameEdit, ["refresh", "drawItem", "drawChar"]]]
    .forEach(function (pair) {
      if (!pair[0]) return;
      pair[1].forEach(function (f) {
        var original = pair[0].prototype[f];
        if (original) pair[0].prototype[f] = function () {
          picking++;
          try { return original.apply(this, arguments); } finally { picking--; }
        };
      });
    });

  var _drawText = Window_Base.prototype.drawText;
  Window_Base.prototype.drawText = function (text, x, y, maxWidth, align) {
    return _drawText.call(this, shown(text), x, y, maxWidth, align);
  };
  // drawTextEx: text with escape codes (help windows, HUD plugins). Message windows don't use it, so no line is
  // translated twice; database texts are already English by then and skipped by the Japanese check.
  var _drawTextEx = Window_Base.prototype.drawTextEx;
  Window_Base.prototype.drawTextEx = function (text, x, y, width) {
    text = shown(text);
    return _drawTextEx.apply(this, [text, x, y, width].concat([].slice.call(arguments, 4)));
  };

  // -------------------------------------------------------------------------------- database and menus
  // Actors are not in this list: the game copies their name, nickname and profile into the save file and compares
  // names in event conditions, so these stay the original everywhere the game reads them. They are translated where
  // they are drawn (drawText, drawTextEx, actorName, partyMemberName, Sprite_Name).
  var FIELDS = {
    $dataClasses: ["name"],
    $dataSkills: ["name", "description", "message1", "message2"], $dataItems: ["name", "description"],
    $dataWeapons: ["name", "description"], $dataArmors: ["name", "description"], $dataEnemies: ["name"],
    $dataStates: ["name", "message1", "message2", "message3", "message4"]
  };
  function translateObjects(list, fields) {
    var refs = [];
    (list || []).forEach(function (o) { if (o) fields.forEach(function (f) { if (typeof o[f] === "string" && o[f]) refs.push([o, f]); }); });
    var out = trBatch(refs.map(function (r) { return r[0][r[1]]; }), "text");
    refs.forEach(function (r, i) { r[0][r[1]] = out[i]; });
  }
  function translateArray(arr) {
    if (!arr) return;
    var out = trBatch(arr, "text");
    for (var i = 0; i < arr.length; i++) arr[i] = out[i];
  }

  function translatedValue(owner, f) {      // a method whose result is only ever drawn
    var original = owner && owner.prototype[f];
    if (original) owner.prototype[f] = function () { return trBatch([original.apply(this, arguments)], "text")[0]; };
  }
  translatedValue(Window_Base, "actorName");           // \N[n] in a message
  translatedValue(Window_Base, "partyMemberName");     // \P[n]
  translatedValue(window.Sprite_Name, "name");         // MZ: the battle status window draws it straight on a bitmap

  var _onLoad = DataManager.onLoad;
  DataManager.onLoad = function (object) {
    _onLoad.call(this, object);
    try {
      for (var name in FIELDS) if (window[name] === object) translateObjects(object, FIELDS[name]);
      if (object === window.$dataActors) {      // asked for ahead, so the first menu already shows them translated
        var seen = [];
        object.forEach(function (o) { if (o) seen.push(o.name, o.nickname, o.profile); });
        trBatch(seen, "text");
        actorValues = [];
        object.forEach(function (o) {
          if (o) [o.name, o.nickname].forEach(function (v) { if (v && SRC_RE.test(v)) actorValues.push(v); });
        });
        actorValues.sort(function (a, b) { return b.length - a.length; });     // the longer name first
      }
      if (object === window.$dataSystem) {
        var t = object.terms;
        ["basic", "commands", "params"].forEach(function (k) { translateArray(t[k]); });
        var keys = Object.keys(t.messages || {}), vals = trBatch(keys.map(function (k) { return t.messages[k]; }), "text");
        keys.forEach(function (k, i) { t.messages[k] = vals[i]; });
        ["elements", "skillTypes", "weaponTypes", "armorTypes", "equipTypes"].forEach(function (k) { translateArray(object[k]); });
      }
      if (object === window.$dataMap && object.displayName) object.displayName = trBatch([object.displayName], "text")[0];
    } catch (e) { console.warn("lenslate:", e); }
  };
})();
