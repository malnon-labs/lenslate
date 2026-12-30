"""lenslate's own windows in other languages.

    _("Pick area…")  ->  "Selecionar área…" when the window language is Portuguese (Brazil)
    ngettext("Saved %d correction.", "Saved %d corrections.", n) % n      a count: the language's plural forms
    pgettext("verb", "Remove")                                            the same English, another meaning
    raise RuntimeError(later("%s is damaged", name))                      English until a window shows it: shown_text(e)

Catalogs: i18n/<code>.po (gettext; template i18n/lenslate.pot). msgid is the English text exactly as written in the
code (a template like "Hotkey: %s." is translated before it is filled in); a text missing from a catalog, or marked
fuzzy, stays English, so a partial catalog is fine. Translators edit the .po files themselves (Weblate, Poedit,
Lokalize, a text editor); `python3 popo.py update` brings them in step with the code. docs/dev/TRANSLATING.md.

Language: [general] ui_language (auto = from the system: LANGUAGE / LC_ALL / LC_MESSAGES / LANG).

    python3 i18n.py missing pt       the texts the Portuguese catalog does not have yet
"""
import ast
import gettext
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DIR = os.path.join(HERE, "i18n")
LANGS = {"en": "English", "pt": "Português (Brasil)", "zh": "简体中文", "ja": "日本語", "ko": "한국어",
         "ru": "Русский"}
RTL = {"ar", "he", "fa", "ur"}     # written right to left: the windows are mirrored (none of LANGS yet)
# plural rules (gettext Plural-Forms) for the header of a new catalog; a catalog's own header wins when it is read
PLURALS = {"en": "nplurals=2; plural=(n != 1);", "pt": "nplurals=2; plural=(n > 1);",
           "zh": "nplurals=1; plural=0;", "ja": "nplurals=1; plural=0;", "ko": "nplurals=1; plural=0;",
           "ru": "nplurals=3; plural=(n%10==1 && n%100!=11 ? 0 : n%10>=2 && n%10<=4 && (n%100<10 || n%100>=20) "
                 "? 1 : 2);"}
CTX = "\x04"        # msgctxt + CTX + msgid: gettext's own key for a text with a context
_cat = {}
_plural = {}
_lang = [None]


def system_language(env=None):
    env = os.environ if env is None else env
    for var in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        for part in (env.get(var) or "").split(":"):
            code = part.split(".")[0].split("_")[0].split("-")[0].lower()
            if code in LANGS:
                return code
        # LANGUAGE is a list of choices ("de_DE:pt_BR"): the whole of it before giving up
        if any(p.split(".")[0].lower() not in ("", "c", "posix") for p in (env.get(var) or "").split(":")):
            return "en"
    code = _windows_language().split("-")[0].lower()
    return code if code in LANGS else "en"


def _windows_language():
    """The language Windows shows its own windows in ("pt-BR"); empty elsewhere."""
    if sys.platform != "win32":
        return ""
    import ctypes
    k = ctypes.windll.kernel32
    name = ctypes.create_unicode_buffer(85)
    return name.value if k.LCIDToLocaleName(k.GetUserDefaultUILanguage(), name, 85, 0) else ""


def language():
    """The window language code ('en', 'pt', ...)."""
    if _lang[0] is None:
        want = "auto"
        try:
            import config as cfgmod
            want = cfgmod.get("general.ui_language")
        except Exception:  # noqa: BLE001 - no config yet: follow the system
            pass
        _lang[0] = want if want in LANGS else system_language()
    return _lang[0]


def set_language(code):
    """Use another catalog from now on (windows built after this show it)."""
    _lang[0] = code if code in LANGS else system_language()
    _cat.clear()


def plural_forms(header):
    """(nplurals, function n -> form index) from a Plural-Forms header value."""
    m = re.search(r"nplurals\s*=\s*(\d+)\s*;\s*plural\s*=\s*(.+?);?\s*$", header or "")
    if not m:
        return 2, lambda n: int(n != 1)
    return int(m.group(1)), gettext.c2py(m.group(2))


def parse_po(text):
    """(header {name: value}, [entry]) of a .po text. An entry is a dict: ctx, id, plural, str (one text) or strs
    (the plural forms), flags, refs, comments. Multi-line strings, comments and obsolete (#~) entries are handled."""
    entries, cur, key = [], None, None

    def new():
        return {"ctx": None, "id": None, "plural": None, "str": None, "strs": {}, "flags": set(), "refs": [],
                "comments": []}

    def flush():
        if cur is not None and cur["id"] is not None:
            entries.append(cur)

    cur = new()
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            flush()
            cur, key = new(), None
            continue
        if line.startswith("#~"):
            continue
        if line.startswith("#") and (cur["str"] is not None or cur["strs"]):   # no blank line between two entries
            flush()
            cur, key = new(), None
        if line.startswith("#,"):
            cur["flags"].update(f.strip() for f in line[2:].split(","))
            continue
        if line.startswith("#:"):
            cur["refs"] += line[2:].split()
            continue
        if line.startswith("#"):
            cur["comments"].append(line[2:].strip() if line[:2] in ("#.", "# ") else line[1:].strip())
            continue
        m = re.match(r"(msgctxt|msgid_plural|msgid|msgstr)(?:\[(\d+)\])?\s+(.*)$", line)
        if m:
            kind, idx, val = m.group(1), m.group(2), _unquote(m.group(3))
            if kind == "msgctxt" and cur["id"] is not None:      # no blank line between two entries
                flush()
                cur = new()
            if kind == "msgid" and cur["id"] is not None and (cur["str"] is not None or cur["strs"]):
                flush()
                cur = new()
            key = (kind, idx)
            if kind == "msgstr" and idx is not None:
                cur["strs"][int(idx)] = val
            else:
                cur[{"msgctxt": "ctx", "msgid_plural": "plural", "msgid": "id", "msgstr": "str"}[kind]] = val
        elif line.startswith('"') and key:
            kind, idx = key
            if kind == "msgstr" and idx is not None:
                cur["strs"][int(idx)] += _unquote(line)
            else:
                f = {"msgctxt": "ctx", "msgid_plural": "plural", "msgid": "id", "msgstr": "str"}[kind]
                cur[f] += _unquote(line)
    flush()
    header = {}
    for e in entries:
        if e["id"] == "" and e["ctx"] is None:
            for row in (e["str"] or "").splitlines():
                name, _sep, val = row.partition(":")
                if _sep:
                    header[name.strip()] = val.strip()
    entries = [e for e in entries if not (e["id"] == "" and e["ctx"] is None)]
    for e in entries:
        e["strs"] = [e["strs"][i] for i in sorted(e["strs"])]
    return header, entries


def _unquote(s):
    s = s.strip()
    if not (s.startswith('"') and s.endswith('"')):
        raise ValueError("not a quoted string: " + s[:30])
    return re.sub(r'\\(.)', lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s[1:-1])


def po_path(code):
    return os.path.join(DIR, code + ".po")


def catalog(code=None):
    """{msgid (or msgctxt + CTX + msgid): translation (a text, or a list of plural forms)} of one language."""
    code = code or language()
    if code not in _cat:
        data, rule = {}, plural_forms(PLURALS.get(code))
        if code != "en":
            try:
                with open(po_path(code), encoding="utf-8") as f:
                    header, entries = parse_po(f.read())
                rule = plural_forms(header.get("Plural-Forms") or PLURALS.get(code))
                for e in entries:
                    if "fuzzy" in e["flags"]:      # gettext's rule: a guess that needs checking is not shown
                        continue
                    key = e["id"] if e["ctx"] is None else e["ctx"] + CTX + e["id"]
                    if e["plural"] is not None:
                        if e["strs"] and all(e["strs"]):
                            data[key] = list(e["strs"])
                    elif e["str"]:
                        data[key] = e["str"]
            except (OSError, ValueError):
                data = {}
        _cat[code], _plural[code] = data, rule[1]
    return _cat[code]


def _(text):
    """The text in the window language (English when the catalog has no entry)."""
    if not isinstance(text, str) or not text:
        return text
    v = catalog().get(text, text)
    return _paths(v if isinstance(v, str) else text)


# lenslate's folders as the texts name them (Linux) and as they are called on Windows
_WINDOWS_PATHS = (("~/.config/lenslate/", "%APPDATA%\\lenslate\\"), ("~/.cache/lenslate/", "%LOCALAPPDATA%\\lenslate\\cache\\"),
                  ("~/.local/share/lenslate/", "%LOCALAPPDATA%\\lenslate\\"))


def _paths(text, win=sys.platform == "win32"):
    if win and "~/." in text:
        for a, b in _WINDOWS_PATHS:
            text = text.replace(a, b)
    return text


def pgettext(context, text):
    """A text whose English is shared with another, different meaning ("Remove" a model / "Remove" a hook...)."""
    v = catalog().get(context + CTX + text)
    return v if isinstance(v, str) else _(text)


def listed(items):
    """Names one after the other, with the comma of the window's language."""
    return ("、" if language() in ("zh", "ja") else ", ").join(items)


def ngettext(singular, plural, n):
    """A text with a count, in the window language's plural form for n ("1 correction" / "5 corrections")."""
    code = language()
    forms = catalog(code).get(singular)
    if isinstance(forms, list):
        try:
            i = int(_plural[code](n))
        except (ArithmeticError, ValueError):    # a broken Plural-Forms rule: the last form is the most general
            i = len(forms) - 1
        return forms[min(i, len(forms) - 1)]
    return singular if n == 1 else plural


def N_(text):
    """Marks a text that is translated later, where it is shown (kept in a table: page names, tray entries)."""
    return text


class Later(str):
    """An English text that a window can still show in its own language (made with later())."""

    def __new__(cls, text, args=()):
        args = tuple(reason(a) if isinstance(a, BaseException) else a for a in args)
        self = super().__new__(cls, text % args if args else text)
        self.text, self.values = text, args
        return self

    def shown(self):
        text = _(self.text)
        return text % tuple(a.shown() if isinstance(a, Later) else a for a in self.values) if self.values else text


def later(text, *values):
    """The text of an error or of a progress step: English where the command line prints it, a log keeps it or the code
    compares it; shown_text() gives it in the window language. later("%s is damaged", name), not later("..." % name).

        raise RuntimeError(later("%s is damaged", name))         str(e): English; shown_text(e): the window language
    """
    return Later(text, values)


def reason(e):
    """Why something failed, to keep or to pass on: the error's later() text as it is, else its plain text."""
    first = e.args[0] if e.args else None
    return first if isinstance(first, Later) else str(e)


def shown_text(what):
    """An error or a text as a window shows it: a later() text in the window language, anything else as it is."""
    text = reason(what) if isinstance(what, BaseException) else what
    return text.shown() if isinstance(text, Later) else str(text)


def direction(code=None):
    """"rtl" for a language written right to left, else "ltr"."""
    return "rtl" if (code or language()) in RTL else "ltr"


def install_qt(app):
    """Load Qt's own translations (wizard and dialog buttons: Back, Next, Cancel ...) for the window language."""
    code = language()
    if direction(code) == "rtl":       # mirrored windows: sidebar on the right, text from the right
        from PySide6.QtCore import Qt
        app.setLayoutDirection(Qt.RightToLeft)
    if code == "en":
        return
    try:
        from PySide6.QtCore import QLibraryInfo, QTranslator
        qt_code = {"pt": "pt_BR", "zh": "zh_CN"}.get(code, code)
        tr = QTranslator(app)
        if tr.load("qtbase_" + qt_code, QLibraryInfo.path(QLibraryInfo.TranslationsPath)):
            app.installTranslator(tr)
            app._lenslate_qt_tr = tr      # keep it alive
    except Exception:  # noqa: BLE001 - only the standard buttons stay English
        pass


# ------------------------------------------------------------------------------------------------- tools
# functions whose first text argument is shown in a window (besides _ itself)
SHOWN = {"_", "N_", "later", "QAction", "explain", "section_label", "note", "hint", "chip", "message", "QPushButton", "QLabel", "QCheckBox",
         "QRadioButton", "setTitle", "setSubTitle", "setWindowTitle", "setText", "setPlaceholderText", "say",
         "_label", "addItem"}
FILES = ("gui.py", "settingspages.py", "gamespage.py", "parts.py", "playpage.py", "companion.py", "gamebar.py", "pictograms.py", "adaptive.py", "lastarea.py", "firstrun.py", "quickstart.py", "shortcutsdialog.py", "hwcheck.py", "lenslate.py", "config.py",
         "bench.py", "textflow.py", "models.py", "llm.py", "ocrgpu.py", "voices.py", "dictionary.py", "online.py",
         "unityloader.py", "hooks.py", "appmenu.py", "portalcap.py", "hotkeys.py", "names.py", "books.py")
TABLES = {"STEPS", "PLAIN"}
# shown, but kept in tuples and dicts the extractor does not follow (language names, a suffix)
EXTRA = ["Spanish", "Portuguese (Brazil)", "Chinese (Simplified)", "Japanese", "Chinese", "Chinese (Simplified and Traditional)", "English", "Korean", "Russian",
         " (your own choice)"]


def _const(node):
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Mod):    # "text %s" % x: the template
        return _const(node.left)
    return None


class Msg:
    """One text to translate: its context (or None), the English, the English plural (or None), where it is used."""

    def __init__(self, ctx, id, plural=None):
        self.ctx, self.id, self.plural, self.refs = ctx, id, plural, []

    @property
    def key(self):
        return self.id if self.ctx is None else self.ctx + CTX + self.id


def entries(everything=False):
    """Every text the windows show, in the order the code has them, with where each is used (file:line) so a
    translator sees the context: literal texts passed to SHOWN functions, ngettext / pgettext, the option tables,
    EXTRA, and the settings', presets', models' and capture guides' texts. Only texts with words unless everything."""
    out = {}

    def add(ctx, text, plural, ref):
        if not text or not any(c.isalpha() for c in text) or (not everything and not needs_words(text)):
            return
        m = out.get((ctx, text))
        if m is None:
            m = out[(ctx, text)] = Msg(ctx, text, plural)
        m.plural = m.plural or plural
        if ref not in m.refs:
            m.refs.append(ref)

    for fn in FILES:
        tree = ast.parse(open(os.path.join(HERE, fn), encoding="utf-8").read())
        found = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else getattr(node.func, "id", "")
                args = [_const(a) for a in node.args[:3]]
                if name == "ngettext" and len(args) >= 2 and args[0] and args[1]:
                    found.append((node.lineno, node.col_offset, None, args[0], args[1]))
                elif name == "pgettext" and len(args) >= 2 and args[0] and args[1]:
                    found.append((node.lineno, node.col_offset, args[0], args[1], None))
                elif name in SHOWN:
                    for t in args[:2]:
                        if t:
                            found.append((node.lineno, node.col_offset, None, t, None))
            elif isinstance(node, ast.Assign) and any(getattr(t, "id", "") in TABLES for t in node.targets) \
                    and not isinstance(node.value, (ast.Call, ast.GeneratorExp, ast.DictComp)):
                for c in ast.walk(node.value):     # option tables shown in the window (gui.STEPS, gui.PLAIN)
                    t = _const(c)
                    if t and (" " in t.strip() or t[:1].isupper()):
                        found.append((getattr(c, "lineno", node.lineno), getattr(c, "col_offset", 0), None, t, None))
        for line, _col, ctx, text, plural in sorted(found, key=lambda f: (f[0], f[1])):
            add(ctx, text, plural, "%s:%d" % (fn, line))
    for t in EXTRA:
        add(None, t, None, "i18n.py:EXTRA")
    for t, ref in data_texts(with_refs=True):
        add(None, t, None, ref)
    return list(out.values())


def extract():
    """Every text the windows show (the English; a text with a context as msgctxt + CTX + msgid)."""
    return [m.key for m in entries(everything=True)]


def data_texts(with_refs=False):
    """Texts the windows take from lenslate's tables: settings, presets, models, capture guides."""
    import captureinfo
    import config as cfgmod
    import models
    out = [(t, "config.py:SECTIONS") for t in cfgmod.SECTIONS.values()]
    for name, p in cfgmod.PRESETS.items():
        out += [(p.get(k), "config.py:PRESETS[%s]" % name) for k in ("label", "summary", "tradeoff")]
    for name, p in cfgmod.LEVELS.items():
        out += [(p.get(k), "config.py:LEVELS[%s]" % name) for k in ("label", "summary", "tradeoff", "plain")]
    out += [(p["summary"], "config.py:PROFILES[%s]" % name) for name, p in cfgmod.PROFILES.items()]
    import langs
    out += [(name, "langs.py:EXPERIMENTAL") for name in langs.EXPERIMENTAL.values()]
    for s in cfgmod.SCHEMA:
        out += [(s.label, "config.py:%s" % s.key), (cfgmod.HELP_ELSEWHERE.get(s.key, s.help), "config.py:%s" % s.key),
                (cfgmod.HELP_WINDOWS.get(s.key), "config.py:%s" % s.key)]
    for m in models.CATALOG:
        ref = "models.py:%s" % m.name
        out += [(t, ref) for t in (m.title, re.sub(r" \(language model\)$", "", m.title),
                                   re.sub(r"\s*\((?:language|translation|language \+ image) model\)$", "", m.title),
                                   m.about, m.license, m.license.split(" (")[0], getattr(m, "can", ""))]
    for name, g in captureinfo.GUIDES.items():
        out += [(t, "captureinfo.py:%s" % name) for t in [g["title"], g["summary"]] + list(g["tips"])]
    out = [(t, ref) for t, ref in out if t and needs_words(t)]
    return out if with_refs else [t for t, _ref in out]


NOT_TEXT = {"warning", "success", "__other__", "__gguf__", "__more__", "lenslate", "lenslate %s",
            "(described for the chosen model: llm_description)",    # markers and names, not words to translate
            # what `lenslate voice install` prints (voices.install)
            "Downloading Piper (MIT) from %s", "  sha256 %s", "Downloading %s%s\n  licence: %s",
            # model and licence names: the same in every language
            "CC-BY-4.0", "Apache-2.0", "Gemma 4 E2B", "Qwen3.5 4B uncensored", "PLaMo 3 Translate 0.8B",
            "PLaMo 3 Translate 2B", "Hy-MT2 1.8B", "LFM2 350M EN-JP", "Qwen3-VL 4B", "PLaMo Community License",
            "LFM Open License"}


def needs_words(t):
    """A text with words in it (not only placeholders, markup, or an internal marker)."""
    return t not in NOT_TEXT and bool(re.search(r"[A-Za-z]{2}", re.sub(r"<[^>]+>|%[-.0-9]*[sdfr%]|&nbsp;", "", t)))


def main(args):
    if args[:1] == ["missing"] and len(args) > 1:
        have = catalog(args[1])
        miss = [t for t in extract() if t not in have and needs_words(t)]
        print(json.dumps({t: "" for t in miss}, ensure_ascii=False, indent=1))
        print("%d of %d texts missing" % (len(miss), len([t for t in extract() if needs_words(t)])), file=sys.stderr)
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
