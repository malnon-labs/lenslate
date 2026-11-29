"""Chinese pinyin and word-by-word glosses from CC-CEDICT (an optional download, CC BY-SA 4.0).

    lenslate dict install            downloads CC-CEDICT (about 4 MB) into ~/.local/share/lenslate/dict/ and shows its
                                     licence; the file's SHA-256 is printed and kept next to it
    lenslate gloss 你好世界            每个词: pinyin and the first meanings, found by the longest match

The text is cut into words by the longest entry that matches (no morphological analyser): good for game and menu text,
wrong now and then on ambiguous strings. Without the dictionary installed `gloss` says how to get it and lenslate
works as before. Japanese needs JMdict and a word splitter: still open.
"""
import gzip
import hashlib
import io
import os
import re
import sys
import urllib.request
import zipfile

import config as cfgmod

DIR = os.path.join(cfgmod.DATA_DIR, "dict")
PATH = os.path.join(DIR, "cedict_ts.u8")
URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.zip"
LICENCE = "CC-CEDICT, (c) MDBG, licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)"
MAX_WORD = 10

_LINE = re.compile(r"^(\S+) (\S+) \[([^\]]*)\] /(.*)/\s*$")
_TONE = {"a": "āáǎà", "e": "ēéěè", "i": "īíǐì", "o": "ōóǒò", "u": "ūúǔù", "ü": "ǖǘǚǜ"}


def tone_marks(syllable):
    """'hao3' -> 'hǎo', 'lu:4' -> 'lǜ', 'ma5' -> 'ma'. The mark goes on a, e, or the o of ou, else the last vowel."""
    m = re.match(r"^([A-Za-züÜ:]+?)([1-5])?$", syllable)
    if not m:
        return syllable
    body, tone = m.group(1).replace("u:", "ü").replace("U:", "Ü").replace("v", "ü"), m.group(2)
    if not tone or tone == "5":
        return body
    low = body.lower()
    idx = low.find("a") if "a" in low else low.find("e") if "e" in low else low.find("ou") if "ou" in low else -1
    if idx < 0:
        vowels = [i for i, c in enumerate(low) if c in "aeiouü"]
        idx = vowels[-1] if vowels else -1
    if idx < 0:
        return body
    ch = low[idx]
    marked = _TONE[ch][int(tone) - 1]
    return body[:idx] + (marked.upper() if body[idx].isupper() else marked) + body[idx + 1:]


def pinyin(numbered):
    return " ".join(tone_marks(s) for s in numbered.split())


def parse(text):
    """{word: (pinyin numbered, [meanings])} for both the traditional and the simplified spelling. When a word has
    several entries (readings), the meanings are joined in file order and the first reading is kept."""
    d = {}
    for line in text.splitlines():
        if line.startswith("#"):
            continue
        m = _LINE.match(line)
        if not m:
            continue
        trad, simp, py, defs = m.groups()
        meanings = [_clean(x) for x in defs.split("/") if x and not x.startswith("CL:")]
        for w in {trad, simp}:
            if w not in d:
                d[w] = (py, meanings)
            elif d[w][0][:1].isupper() and py[:1].islower():
                d[w] = (py, meanings + d[w][1])        # the ordinary word before the name / abbreviation
            else:
                d[w] = (d[w][0], d[w][1] + meanings)
    return d


_XREF = re.compile(r"(?:\w+\|)?(\w+)\[[^\]]*\]")
_CL = re.compile(r"\s*\(CL:[^)]*\)")


def _clean(meaning):
    """Cross references '新疆[Xin1 jiang1]' and '(CL:張|张[zhang1])' are noise in a gloss."""
    return _XREF.sub(r"\1", _CL.sub("", meaning)).strip()


def segment(text, d):
    """[(chunk, entry or None)]: the longest dictionary word at each position; other characters pass through."""
    out, i = [], 0
    while i < len(text):
        for n in range(min(MAX_WORD, len(text) - i), 0, -1):
            w = text[i:i + n]
            if w in d:
                out.append((w, d[w]))
                i += n
                break
        else:
            c = text[i]
            if out and out[-1][1] is None and (c.isspace() == out[-1][0][-1].isspace()):
                out[-1] = (out[-1][0] + c, None)
            else:
                out.append((c, None))
            i += 1
    return out


def gloss(text, d, meanings=2):
    """[(word, pinyin with tone marks, 'first meaning; second')] for the words found; lone other text is skipped."""
    rows = []
    for w, e in segment(text, d):
        if e:
            rows.append((w, pinyin(e[0]), "; ".join(e[1][:meanings])))
    return rows


def pinyin_line(text, d):
    """The whole line in pinyin, unknown parts left as they are."""
    return " ".join(pinyin(e[0]) if e else w.strip() for w, e in segment(text, d) if (e or w.strip()))


_cache = {}


def load(path=None):
    """The dictionary, read once (about 120k entries, ~0.5 s), or None when it is not installed."""
    path = path or PATH
    if path in _cache:
        return _cache[path]
    try:
        with open(path, encoding="utf-8") as f:
            _cache[path] = parse(f.read())
    except OSError:
        _cache[path] = None
    return _cache[path]


def install(opener=urllib.request.urlopen, dest=None):
    """Download the dictionary. Returns (path, sha256 of the downloaded file)."""
    dest = dest or PATH
    req = urllib.request.Request(URL, headers={"User-Agent": "lenslate"})
    with opener(req, timeout=60) as r:
        raw = r.read(40 * 1024 * 1024)
    digest = hashlib.sha256(raw).hexdigest()
    if raw[:2] == b"PK":
        with zipfile.ZipFile(io.BytesIO(raw)) as z:
            name = next(n for n in z.namelist() if n.endswith(".u8"))
            text = z.read(name)
    elif raw[:2] == b"\x1f\x8b":
        text = gzip.decompress(raw)
    else:
        text = raw
    if not parse(text.decode("utf-8")):
        raise ValueError("the download is not a CC-CEDICT file")
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".tmp"
    with open(tmp, "wb") as f:
        f.write(text)
    os.replace(tmp, dest)
    with open(dest + ".sha256", "w", encoding="utf-8") as f:
        f.write("%s  downloaded file, %s\n" % (digest, URL))
    _cache.pop(dest, None)
    return dest, digest


def cli(args):
    if args[:2] == ["dict", "install"] or args[:1] == ["install"]:
        print("Downloading CC-CEDICT from %s\nLicence: %s" % (URL, LICENCE))
        path, digest = install()
        print("saved %s\nsha256 of the download: %s" % (path, digest))
        return 0
    d = load()
    if d is None:
        print("The Chinese dictionary is not installed. It is an optional download (about 4 MB, %s):\n  lenslate dict install" % LICENCE)
        return 1
    for t in args:
        print(pinyin_line(t, d))
        for w, py, g in gloss(t, d):
            print("  %s  %s  %s" % (w, py, g))
    return 0 if args else 2
