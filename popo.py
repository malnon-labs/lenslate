"""Window translations as gettext .po files (for Weblate, Poedit and other translators' tools) and back.

    python3 popo.py export OUT_DIR          one <lang>.po per language in i18n/, with every text the windows show
                                            (untranslated ones get an empty msgstr)
    python3 popo.py import FILE.po          merge the translated entries of a .po file into i18n/<lang>.json
    python3 popo.py check FILE.po           say what a .po file would change, without writing

The running app keeps reading the JSON catalogs (keyed by the English text; a missing entry stays English): the .po
files are a way to edit them, not a second source of truth. msgid is the English text, so a translator never sees
keys. Placeholders (%s, %d) must be the same in msgid and msgstr; entries that break that are refused on import.
"""
import json
import os
import re
import sys

import i18n

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = re.compile(r"%[-.0-9]*[sdfr%]")


def quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def unquote(s):
    s = s.strip()
    if not (s.startswith('"') and s.endswith('"')):
        raise ValueError("not a quoted string: " + s[:30])
    return re.sub(r'\\(.)', lambda m: {"n": "\n", "t": "\t"}.get(m.group(1), m.group(1)), s[1:-1])


def dump(lang, catalog, texts):
    """The .po text for one language."""
    out = ['# lenslate window translations, %s. Edit msgstr only; msgid is the English text of the window.' % lang,
           'msgid ""', 'msgstr ""', '"Content-Type: text/plain; charset=UTF-8\\n"', '"Language: %s\\n"' % lang, ""]
    for t in sorted(texts):
        out.append("msgid " + quote(t))
        out.append("msgstr " + quote(catalog.get(t, "")))
        out.append("")
    return "\n".join(out)


def load(text):
    """{msgid: msgstr} and the language of a .po text. Handles multi-line strings and skips the header and comments."""
    entries, lang, cur, key = {}, None, {"msgid": None, "msgstr": None}, None
    def flush():
        if cur["msgid"] is not None and cur["msgstr"] is not None:
            entries[cur["msgid"]] = cur["msgstr"]
        cur["msgid"] = cur["msgstr"] = None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            if not line:
                flush()
            continue
        m = re.match(r"(msgid|msgstr)\s+(.*)$", line)
        if m:
            key = m.group(1)
            if key == "msgid" and cur["msgstr"] is not None:
                flush()
            cur[key] = unquote(m.group(2))
        elif line.startswith('"') and key:
            cur[key] += unquote(line)
    flush()
    header = entries.pop("", "")
    m = re.search(r"^Language:\s*(\S+)", header, re.M)
    lang = m.group(1) if m else None
    return entries, lang


def merge(old, new, texts=None):
    """(merged catalog, accepted, refused): translated entries of `new` over `old`. An entry is refused when its
    msgid is not a text the windows show, or its placeholders differ."""
    shown = set(texts if texts is not None else i18n.extract())
    merged, ok, bad = dict(old), 0, []
    for en, tr in new.items():
        if not tr.strip() or tr == old.get(en):
            continue
        if en not in shown or SPEC.findall(en) != SPEC.findall(tr):
            bad.append(en[:50])
            continue
        merged[en] = tr
        ok += 1
    return dict(sorted(merged.items())), ok, bad


def export(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    texts = [t for t in i18n.extract() if i18n.needs_words(t)]
    paths = []
    for code in i18n.LANGS:
        if code == "en":
            continue
        p = os.path.join(out_dir, code + ".po")
        with open(p, "w", encoding="utf-8") as f:
            f.write(dump(code, i18n.catalog(code), texts))
        paths.append(p)
    return paths


def import_po(path, write=True):
    with open(path, encoding="utf-8") as f:
        new, lang = load(f.read())
    lang = lang or os.path.splitext(os.path.basename(path))[0]
    if lang not in i18n.LANGS or lang == "en":
        raise ValueError("unknown language %r (the file's Language header or its name)" % lang)
    cat_path = os.path.join(HERE, "i18n", lang + ".json")
    with open(cat_path, encoding="utf-8") as f:
        old = json.load(f)
    merged, ok, bad = merge(old, new)
    if write and ok:
        with open(cat_path, "w", encoding="utf-8") as f:
            json.dump(merged, f, ensure_ascii=False, indent=1)
            f.write("\n")
    return lang, ok, bad


def main(args):
    if args[:1] == ["export"] and len(args) == 2:
        for p in export(args[1]):
            print(p)
        return 0
    if args[:1] in (["import"], ["check"]) and len(args) == 2:
        lang, ok, bad = import_po(args[1], write=args[0] == "import")
        print("%s: %d entries %s%s" % (lang, ok, "merged" if args[0] == "import" else "would change",
                                       "; refused: " + ", ".join(bad) if bad else ""))
        return 1 if bad else 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
