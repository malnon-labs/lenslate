"""The window translations: gettext .po catalogs in i18n/ (what the app reads, and what translators edit).

    python3 popo.py update             bring i18n/lenslate.pot and every i18n/<lang>.po in step with the code: new texts
                                       are added (empty), texts the code no longer has are dropped, translations kept
    python3 popo.py check [FILE.po…]   what is wrong in the catalogs (default: all of i18n/*.po): a placeholder
                                       (%s, %d) that differs from the English, a wrong number of plural forms, a text
                                       the windows no longer show; exit 1 when anything is
    python3 popo.py import FILE.po     merge the translated entries of a .po edited elsewhere (Poedit, an older
                                       copy) into i18n/<lang>.po; refused entries are listed and left out
    python3 popo.py add CODE           start a catalog for a new language (after adding it to i18n.LANGS)

msgid is the English text, so a translator never sees keys; msgctxt only where one English text has two meanings.
A fuzzy entry (Weblate: "needs editing") is not shown: the window keeps the English until it is checked.
"""
import os
import re
import sys

import i18n

HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = re.compile(r"%[-.0-9]*[sdfr%]")
POT = "lenslate.pot"


def i18n_dir():
    return os.path.join(HERE, "i18n")


def quote(s):
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n").replace("\t", "\\t") + '"'


def unquote(s):
    return i18n._unquote(s)


def field(name, text):
    """`name "text"`; a text with line breaks is split after each one (how gettext tools and Weblate write it)."""
    if "\n" not in text[:-1]:
        return ["%s %s" % (name, quote(text))]
    parts = re.findall(r"[^\n]*\n|[^\n]+$", text)
    return ['%s ""' % name] + [quote(p) for p in parts]


def header(lang):
    name = i18n.LANGS.get(lang, lang) if lang else "template"
    rows = ["Project-Id-Version: lenslate", "Report-Msgid-Bugs-To: https://github.com/malnon-labs/lenslate/issues",
            "Language: %s" % (lang or ""), "MIME-Version: 1.0", "Content-Type: text/plain; charset=UTF-8",
            "Content-Transfer-Encoding: 8bit"]
    if lang:
        rows.append("Plural-Forms: %s" % i18n.PLURALS.get(lang, "nplurals=2; plural=(n != 1);"))
    out = ["# lenslate window texts: %s." % name,
           "# msgid is the English text of the window; translate msgstr. Placeholders (%s, %d) must stay.",
           "# This file is updated by `python3 popo.py update`; how to help: docs/dev/TRANSLATING.md",
           "#", 'msgid ""', 'msgstr ""']
    return out + [quote(r + "\n") for r in rows] + [""]


def nplurals(lang, old_header=None):
    return i18n.plural_forms((old_header or {}).get("Plural-Forms") or i18n.PLURALS.get(lang, ""))[0]


def dump(lang, msgs, old=None, old_header=None):
    """The .po text: every text of msgs (i18n.Msg), with the translations of `old` ({key: entry dict})."""
    old = old or {}
    n = nplurals(lang, old_header) if lang else 2
    out = header(lang)
    if lang and old_header and old_header.get("Plural-Forms"):     # a language's own rule (set by a translator) stays
        out = [("\"Plural-Forms: %s\\n\"" % old_header["Plural-Forms"]) if r.startswith('"Plural-Forms:') else r
               for r in out]
    for m in msgs:
        e = old.get(m.key)
        refs = m.refs
        for i in range(0, len(refs), 4):
            out.append("#: " + " ".join(refs[i:i + 4]))
        flags = set(e["flags"]) - {"python-format"} if e else set()
        if SPEC.search(m.id) or (m.plural and SPEC.search(m.plural)):
            flags.add("python-format")
        if flags:
            out.append("#, " + ", ".join(sorted(flags)))
        if m.ctx is not None:
            out += field("msgctxt", m.ctx)
        out += field("msgid", m.id)
        if m.plural is not None:
            out += field("msgid_plural", m.plural)
            forms = (e["strs"] if e and e["strs"] else []) if lang else []
            for i in range(n if lang else 2):
                out += field("msgstr[%d]" % i, forms[i] if i < len(forms) else "")
        else:
            out += field("msgstr", (e["str"] or "") if (e and lang) else "")
        out.append("")
    return "\n".join(out)


def read(path):
    with open(path, encoding="utf-8") as f:
        head, entries = i18n.parse_po(f.read())
    return head, {(e["id"] if e["ctx"] is None else e["ctx"] + i18n.CTX + e["id"]): e for e in entries}


def languages():
    return [c for c in i18n.LANGS if c != "en"]


def update(msgs=None):
    """Write the template and every catalog in step with the code. Returns the paths that changed."""
    msgs = msgs if msgs is not None else i18n.entries()
    changed = []
    targets = [(None, os.path.join(i18n_dir(), POT))] + [(c, i18n.po_path(c)) for c in languages()]
    for lang, path in targets:
        head, old = read(path) if (lang and os.path.exists(path)) else ({}, {})
        text = dump(lang, msgs, old, head)
        try:
            with open(path, encoding="utf-8") as f:
                same = f.read() == text
        except OSError:
            same = False
        if not same:
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            changed.append(path)
    i18n._cat.clear()
    return changed


def problems(path, msgs=None):
    """What is wrong in one catalog: [text]."""
    msgs = msgs if msgs is not None else i18n.entries()
    known = {m.key: m for m in msgs}
    head, entries = read(path)
    lang = head.get("Language") or os.path.splitext(os.path.basename(path))[0]
    n = nplurals(lang, head)
    out = []
    for key, e in entries.items():
        short = e["id"][:50]
        m = known.get(key)
        if m is None:
            if e["str"] or any(e["strs"]):
                out.append("not shown by the windows any more: %r" % short)
            continue
        if e["plural"] is not None:
            if any(e["strs"]):
                if len(e["strs"]) != n:
                    out.append("%d plural forms instead of %d: %r" % (len(e["strs"]), n, short))
                for f in e["strs"]:
                    if f and SPEC.findall(f) != SPEC.findall(m.plural or e["plural"]):
                        out.append("placeholders differ from the English: %r" % short)
        elif e["str"] and SPEC.findall(e["str"]) != SPEC.findall(e["id"]):
            out.append("placeholders differ from the English: %r" % short)
    return out


def merge_po(src, lang=None, write=True):
    """Merge the translated, valid entries of `src` into i18n/<lang>.po. Returns (lang, accepted, refused)."""
    head, new = read(src)
    lang = lang or head.get("Language") or os.path.splitext(os.path.basename(src))[0]
    if lang not in i18n.LANGS:
        # Poedit and Weblate write pt_BR, zh_CN, ja_JP. Only spellings of what we ship: zh_TW is another script
        # and pt_PT another Portuguese, so they are refused rather than merged over ours
        same = lang.replace("-", "_")
        if same in ("pt_BR", "zh_CN", "zh_SG", "zh_Hans", "zh_Hans_CN"):
            lang = same.split("_")[0]
        elif same.split("_")[0] not in ("pt", "zh"):
            lang = same.split("_")[0]
    if lang not in i18n.LANGS or lang == "en":
        raise ValueError("unknown language %r (the file's Language header or its name)" % lang)
    msgs = i18n.entries()
    known = {m.key: m for m in msgs}
    dest = i18n.po_path(lang)
    dhead, old = read(dest) if os.path.exists(dest) else ({}, {})
    n = nplurals(lang, dhead)
    ok, bad = 0, []
    for key, e in new.items():
        m = known.get(key)
        translated = e["str"] if e["plural"] is None else (e["strs"] if any(e["strs"]) else None)
        if not translated or "fuzzy" in e["flags"]:
            continue
        cur = old.get(key)
        if cur and (cur["str"] if e["plural"] is None else cur["strs"]) == translated:
            continue
        if m is None:
            bad.append(e["id"][:50])
            continue
        if e["plural"] is None:
            valid = SPEC.findall(translated) == SPEC.findall(m.id)
        else:
            valid = len(translated) == n and all(SPEC.findall(f) == SPEC.findall(m.plural or "") for f in translated)
        if not valid:
            bad.append(e["id"][:50])
            continue
        old[key] = dict(e, flags=set(e["flags"]) - {"fuzzy"})
        ok += 1
    if write and ok:
        with open(dest, "w", encoding="utf-8") as f:
            f.write(dump(lang, msgs, old, dhead))
        i18n._cat.clear()
    return lang, ok, bad


def add(code):
    if code not in i18n.LANGS or code == "en":
        raise ValueError("add %r to LANGS in i18n.py first (code: name in its own language)" % code)
    path = i18n.po_path(code)
    if os.path.exists(path):
        raise ValueError("%s exists already" % path)
    with open(path, "w", encoding="utf-8") as f:
        f.write(dump(code, i18n.entries()))
    return path


def main(args):
    try:
        if args == ["update"]:
            changed = update()
            print("\n".join(changed) if changed else "the catalogs are in step with the code")
            return 0
        if args[:1] == ["check"]:
            import glob
            paths = args[1:] or sorted(glob.glob(os.path.join(i18n_dir(), "*.po")))
            bad = 0
            for p in paths:
                for line in problems(p):
                    print("%s: %s" % (p, line))
                    bad += 1
            print("%d problem%s" % (bad, "" if bad == 1 else "s"))
            return 1 if bad else 0
        if args[:1] == ["import"] and len(args) == 2:
            lang, ok, bad = merge_po(args[1])
            print("%s: %d entries merged%s" % (lang, ok, "; refused: " + ", ".join(bad) if bad else ""))
            return 1 if bad else 0
        if args[:1] == ["add"] and len(args) == 2:
            print(add(args[1]))
            return 0
    except ValueError as e:
        print("popo: %s" % e, file=sys.stderr)
        return 2
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
