"""Pinyin, readings and word-by-word glosses from two optional dictionaries: CC-CEDICT (Chinese) and JMdict (Japanese),
both CC BY-SA, both downloads.

    lenslate dict install [zh|ja]    downloads CC-CEDICT (about 4 MB) and / or JMdict (10 MB, about 25 MB on disk) into
                                     ~/.local/share/lenslate/dict/, shows the licence and prints the SHA-256 of the file
    lenslate gloss 你好世界           word by word: pinyin and the first meanings
    lenslate gloss 新しい武器         word by word: kana reading, romaji and the first meanings (kana in the text -> Japanese)
    lenslate gloss --ja 戦闘開始       the same for text with kanji only (it is read as Chinese unless --ja says Japanese)

The text is cut into words by the longest entry that matches (no morphological analyser): good for game and menu text,
wrong now and then on ambiguous strings. Japanese words are found in their dictionary form only: an inflected verb or
adjective (食べた, 新しかった) is not matched. Without a dictionary installed `gloss` says how to get it and lenslate
works as before.
"""
import gzip
import hashlib
import io
import os
import re
import sqlite3
import threading
import urllib.parse
import urllib.request
import zipfile

import config as cfgmod
import plat
from i18n import later

DIR = os.path.join(cfgmod.DATA_DIR, "dict")
PATH = os.path.join(DIR, "cedict_ts.u8")
URL = "https://www.mdbg.net/chinese/export/cedict/cedict_1_0_ts_utf-8_mdbg.zip"
LICENCE = "CC-CEDICT, (c) MDBG, licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/)"
MAX_WORD = 10

_LINE = re.compile(r"^(\S+) (\S+) \[([^\]]*)\] /(.*)/\s*$")
_TONE = {"a": "āáǎà", "e": "ēéěè", "i": "īíǐì", "o": "ōóǒò", "u": "ūúǔù", "ü": "ǖǘǚǜ"}


def _gunzip(raw, cap=600 << 20):
    """gzip.decompress with an end: a download that unpacks to far more than a dictionary is refused."""
    with gzip.GzipFile(fileobj=io.BytesIO(raw)) as f:
        data = f.read(cap + 1)
    if len(data) > cap:
        raise ValueError(later("the download unpacks to something larger than a dictionary"))
    return data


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


class SqlDict:
    """Read-only word -> entry mapping on an SQLite index: the same `in` and `[]` as the dict parse() returns, but the
    dictionary stays on disk (JMdict as a Python dict took about 200 MB of the overlay's memory and 2 s to read)."""

    def __init__(self, path, kind):
        self.kind = kind          # "zh": (pinyin, [meanings]); "ja": (reading, meaning)
        self.db = sqlite3.connect("file:%s?mode=ro" % urllib.parse.quote(os.path.abspath(path)), uri=True, check_same_thread=False)
        self.lock = threading.Lock()
        self.memo = {}

    def get(self, word, default=None):
        if word in self.memo:
            e = self.memo[word]
        else:
            with self.lock:
                row = self.db.execute("SELECT a, b FROM d WHERE k = ?", (word,)).fetchone()
            e = None if row is None else ((row[0], row[1].split("\t")) if self.kind == "zh" else (row[0], row[1]))
            if len(self.memo) > 5000:
                self.memo.clear()
            self.memo[word] = e
        return default if e is None else e

    def __contains__(self, word):
        return self.get(word) is not None

    def __getitem__(self, word):
        e = self.get(word)
        if e is None:
            raise KeyError(word)
        return e

    def __len__(self):
        with self.lock:
            return self.db.execute("SELECT COUNT(*) FROM d").fetchone()[0]


def build_index(entries, path, kind):
    """Write {word: entry} (as parse() / parse_ja() return it) to an SQLite index, atomically."""
    tmp = path + ".tmp"
    if os.path.exists(tmp):
        os.remove(tmp)
    db = sqlite3.connect(tmp)
    db.execute("CREATE TABLE d (k TEXT PRIMARY KEY, a TEXT, b TEXT) WITHOUT ROWID")
    db.executemany("INSERT INTO d VALUES (?, ?, ?)",
                   ((w, e[0], "\t".join(e[1]) if kind == "zh" else e[1]) for w, e in entries.items()))
    db.commit()
    db.close()
    plat.replace(tmp, path)


def _indexed(path, kind, parser):
    """The index of a dictionary text file, made when missing or older than the text. None when there is no text."""
    if not os.path.exists(path):
        return None
    idx = path + ".sqlite"
    if not os.path.exists(idx) or os.path.getmtime(idx) < os.path.getmtime(path):
        with open(path, encoding="utf-8") as f:
            build_index(parser(f.read()), idx, kind)
    return SqlDict(idx, kind)


_cache = {}


def load(path=None):
    """The Chinese dictionary (an on-disk index, opened at once), or None when it is not installed."""
    path = path or PATH
    if path not in _cache:
        try:
            _cache[path] = _indexed(path, "zh", parse)
        except (OSError, sqlite3.Error):
            _cache[path] = None
    return _cache[path]


# ---------------------------------------------------------------------------------------------------- Japanese
JA_PATH = os.path.join(DIR, "jmdict.tsv")
JA_URL = "https://www.edrdg.org/pub/Nihongo/JMdict_e.gz"
JA_LICENCE = "JMdict, (c) the Electronic Dictionary Research and Development Group, CC BY-SA 4.0 (https://www.edrdg.org/edrdg/licence.html)"
_ENT = re.compile(r"<entry>(.*?)</entry>", re.S)
_TAG = {"keb": re.compile(r"<keb>(.*?)</keb>"), "reb": re.compile(r"<reb>(.*?)</reb>"),
        "gloss": re.compile(r"<gloss(?: [^>]*)?>(.*?)</gloss>")}


def parse_jmdict(xml):
    """TSV lines 'word<TAB>reading<TAB>meanings<TAB>common' from JMdict's XML (read with regular expressions: its
    DOCTYPE defines entities an XML parser would stop on). Only the first sense, up to 3 glosses."""
    out = []
    for body in _ENT.findall(xml):
        kebs, rebs = _TAG["keb"].findall(body), _TAG["reb"].findall(body)
        senses = body.split("<sense>")[1:]
        if not rebs or not senses:
            continue
        gl = [g for g in _TAG["gloss"].findall(senses[0])][:3]
        if not gl:
            continue
        common = "1" if "_pri>" in body else "0"
        for w in (kebs or rebs):
            out.append("\t".join((w, rebs[0], "; ".join(g.replace("\t", " ") for g in gl), common)))
    return out


def parse_ja(text):
    """{word: (reading, meaning)} from the TSV; a common entry replaces an uncommon one of the same spelling."""
    d, rank = {}, {}
    for line in text.splitlines():
        p = line.split("\t")
        if len(p) != 4:
            continue
        w, rd, g, c = p
        if w not in d or (c == "1" and rank[w] == "0"):
            d[w], rank[w] = (rd, g), c
    return d


def segment_ja(text, d):
    """Like segment(), for the Japanese dictionary: [(chunk, (reading, meaning) or None)]. A lone kana the dictionary
    knows only as a particle still matches, which is right for text read word by word."""
    return segment(text, d)


def gloss_ja(text, d):
    import reading
    rows = []
    for w, e in segment_ja(text, d):
        if e:
            rows.append((w, e[0], reading.romanize_kana(e[0]), e[1]))
    return rows


def reading_line_ja(text, d):
    """The line in romaji: dictionary words by their reading (so kanji have one), everything else as it is."""
    import reading
    parts = []
    for w, e in segment_ja(text, d):
        parts.append(reading.romanize_kana(e[0]) if e else w)
    return reading.romanize("".join(p if i == 0 or not p[:1].isalpha() or not parts[i - 1][-1:].isalpha() else " " + p
                                   for i, p in enumerate(parts))).strip()


_ja_cache = {}


def load_ja(path=None):
    path = path or JA_PATH
    if path not in _ja_cache:
        try:
            _ja_cache[path] = _indexed(path, "ja", parse_ja)
        except (OSError, sqlite3.Error):
            _ja_cache[path] = None
    return _ja_cache[path]


def install_ja(opener=urllib.request.urlopen, dest=None):
    dest = dest or JA_PATH
    req = urllib.request.Request(JA_URL, headers={"User-Agent": "lenslate"})
    with opener(req, timeout=120) as r:
        raw = r.read(60 * 1024 * 1024)
    digest = hashlib.sha256(raw).hexdigest()
    xml = (_gunzip(raw) if raw[:2] == b"\x1f\x8b" else raw).decode("utf-8")
    lines = parse_jmdict(xml)
    if len(lines) < 10:
        raise ValueError(later("the download is not a JMdict file"))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    plat.replace(tmp, dest)
    with open(dest + ".sha256", "w", encoding="utf-8") as f:
        f.write("%s  downloaded file, %s\n" % (digest, JA_URL))
    _ja_cache.pop(dest, None)
    load_ja(dest)   # builds the index now, not on the first lookup
    return dest, digest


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
        text = _gunzip(raw)
    else:
        text = raw
    if not parse(text.decode("utf-8")):
        raise ValueError(later("the download is not a CC-CEDICT file"))
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".tmp"
    with open(tmp, "wb") as f:
        f.write(text)
    plat.replace(tmp, dest)
    with open(dest + ".sha256", "w", encoding="utf-8") as f:
        f.write("%s  downloaded file, %s\n" % (digest, URL))
    _cache.pop(dest, None)
    load(dest)
    return dest, digest


def cli(args):
    if args[:2] == ["dict", "install"] or args[:1] == ["install"]:
        which = [a for a in args if a in ("zh", "ja")] or ["zh", "ja"]
        for code in which:
            url, lic, fn = (URL, LICENCE, install) if code == "zh" else (JA_URL, JA_LICENCE, install_ja)
            print("Downloading %s\nLicence: %s" % (url, lic))
            path, digest = fn()
            print("saved %s\nsha256 of the download: %s" % (path, digest))
        return 0
    import langs
    force_ja = "--ja" in args
    args = [a for a in args if a != "--ja"]
    for t in args:
        if force_ja or langs.KANA.search(t):
            d = load_ja()
            if d is None:
                print("The Japanese dictionary is not installed (optional download, 10 MB, %s):\n  lenslate dict install ja" % JA_LICENCE)
                return 1
            print(reading_line_ja(t, d))
            for w, rd, rj, g in gloss_ja(t, d):
                print("  %s  %s  %s  %s" % (w, rd, rj, g))
        else:
            d = load()
            if d is None:
                print("The Chinese dictionary is not installed (optional download, 4 MB, %s):\n  lenslate dict install zh" % LICENCE)
                return 1
            print(pinyin_line(t, d))
            for w, py, g in gloss(t, d):
                print("  %s  %s  %s" % (w, py, g))
    return 0 if args else 2
