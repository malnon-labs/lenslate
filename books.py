"""`lenslate book`: translate a file into a copy beside it. The original is never changed.

    lenslate book <file...> [--out DIR] [--reading accurate|careful|fast|ultrafast] [--translator mt|sugoi|llm|online]
                            [--game NAME]

Comics:     CBZ, ZIP, CBT, CBR, RAR, CB7, 7Z, PDF, and EPUB made of pictures. The translation is drawn on every page, as
            `lenslate batch` does. A CBR comes back as a CBZ (nothing free writes RAR).
Text:       EPUB, FB2, HTML, DOCX, ODT, TXT, MD, and subtitles (SRT, VTT, ASS, SSA). The form of the file stays; only its
            text changes, paragraph by paragraph. A word in bold inside a paragraph loses that.
A file that is already there is never written over: the copy is then called Tale.en-2.epub.

A run that was stopped goes on where it ended: pages are kept in <cache>/books until the file is finished, and lines
are in the saved translations. Files are untrusted: names inside an archive are never used as paths, sizes are capped,
and markup is changed as text, never run or resolved. A file with copy protection is refused.
"""
import contextlib
import html
import io
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import time
import zipfile

import batch
import config as cfgmod
import prose
import seenin
from i18n import later

PICTURES = (".cbz", ".zip", ".cbt", ".cbr", ".rar", ".cb7", ".7z", ".pdf")
TEXTS = (".epub", ".fb2", ".html", ".htm", ".xhtml", ".docx", ".odt", ".txt", ".md", ".srt", ".vtt", ".ass", ".ssa")
ALL = PICTURES + TEXTS
MOST_FILES, MOST_BYTES, MOST_ONE = 20000, 8 << 30, 512 << 20       # in one archive: against a bomb, not a real book
KEEP_DAYS = 14                                                   # pages of a run nobody went on with


class BookError(Exception):
    """Why this file cannot be translated, in words for the user."""


# ------------------------------------------------------------------------------------------------ archives
def natural(name):
    """Sort key: page2 before page10."""
    return [(1, int(p), "") if p.isdecimal() else (0, 0, p.lower()) for p in re.split(r"(\d+)", name) if p]


def is_picture(name):
    base = os.path.basename(name)
    return name.lower().endswith(batch.IMG_EXT) and not base.startswith(".") and "__MACOSX" not in name


def is_page(name):
    """A page, also one of a kind lenslate cannot read: it keeps its place in the book."""
    return is_picture(name) or bool(re.search(r"\.(gif|avif|jxl|tiff?|jp2|heic)$", name, re.I)) and "__MACOSX" not in name


def free(path, taken=os.path.exists):
    """A name nobody uses: Tale.en.cbz, else Tale.en-2.cbz. A file that is there is never written over."""
    stem, ext = os.path.splitext(path)
    n = 1
    while taken(path):
        n += 1
        path = "%s-%d%s" % (stem, n, ext)
    return path


@contextlib.contextmanager
def writing(dst):
    """The name to write to; it gets its real name when all of it is written, and is taken away when that fails."""
    part = free(dst + ".part")
    try:
        yield part
        os.replace(part, free(dst))
    finally:
        with contextlib.suppress(OSError):
            os.remove(part)


def zip_items(path):
    """{name: function giving its bytes} of a ZIP, within the limits."""
    try:
        z = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError):
        raise BookError(later("the file is damaged or is not what its name says")) from None
    infos = [i for i in z.infolist() if not i.is_dir()]
    if len(infos) > MOST_FILES or sum(i.file_size for i in infos) > MOST_BYTES or any(i.file_size > MOST_ONE for i in infos):
        z.close()
        raise BookError(later("the archive is too big"))
    if any(i.flag_bits & 1 for i in infos):
        z.close()
        raise BookError(later("the archive has a password"))
    return z, infos


def _tar(path, folder):
    with tarfile.open(path) as t:
        n = size = 0
        for m in t:
            if not m.isfile() or "__MACOSX" in m.name:
                continue
            n, size = n + 1, size + m.size
            if n > MOST_FILES or size > MOST_BYTES or m.size > MOST_ONE:
                raise BookError(later("the archive is too big"))
            with open(os.path.join(folder, "%06d%s" % (n, os.path.splitext(m.name)[1].lower())), "wb") as f:
                shutil.copyfileobj(t.extractfile(m), f)
            yield m.name, f.name


UNPACKERS = (("7z", ["x", "-y", "-p-", "-o{to}", "--", "{file}"]), ("7zz", ["x", "-y", "-p-", "-o{to}", "--", "{file}"]),
             ("unrar", ["x", "-y", "-p-", "--", "{file}", "{to}/"]), ("unar", ["-q", "-p", "", "-o", "{to}", "{file}"]),
             ("bsdtar", ["-xf", "{file}", "-C", "{to}"]), (r"C:\Windows\System32\tar.exe", ["-xf", "{file}", "-C", "{to}"]))


def _unpack(cmd, to):
    """Runs an unpacker; it is stopped when what it writes grows past the limits. True: all of the archive is there."""
    p = subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    end = time.time() + 900
    try:
        while True:
            try:
                code = p.wait(.5)
            except subprocess.TimeoutExpired:
                code = None
            sizes = [os.lstat(os.path.join(r, f)).st_size for r, _d, fs in os.walk(to) for f in fs if os.path.lexists(os.path.join(r, f))]
            if len(sizes) > MOST_FILES or sum(sizes) > MOST_BYTES or max(sizes, default=0) > MOST_ONE:
                raise BookError(later("the archive is too big"))
            if code is not None:
                return code == 0
            if time.time() > end:
                return False
    finally:
        if p.poll() is None:
            p.kill()
            p.wait()


def _other(path, folder):
    """RAR and 7Z: a program of the system unpacks them into an empty folder."""
    tried = False
    for name, args in UNPACKERS:
        exe = shutil.which(name)
        if not exe:
            continue
        tried = True
        to = tempfile.mkdtemp(dir=folder)
        try:
            whole = _unpack([exe] + [a.format(file=path, to=to) for a in args], to)
        except OSError:
            continue
        if not whole:                                # (cut off or damaged: a part of a comic is not passed off as all of it)
            continue
        got = [os.path.join(r, f) for r, _d, fs in os.walk(to) for f in fs
               if "__MACOSX" not in r and os.path.isfile(os.path.join(r, f)) and not os.path.islink(os.path.join(r, f))]
        if any(is_picture(f) for f in got):                                      # (7z without its RAR part gives nothing: the next one)
            return [(os.path.relpath(f, to), f) for f in got]
    if tried:
        raise BookError(later("it could not be unpacked: it is damaged, has a password, or has no pictures"))
    raise BookError(later("opening RAR and 7Z needs 7-Zip, unrar or unar on this PC: install one of them, or turn the file into a CBZ"))


# ------------------------------------------------------------------------------------------------ pictures
def _pdf_pages(path, folder, progress, stop):
    """Every page of a PDF as a picture. [(file, (width, height) in points)]"""
    try:
        from PySide6.QtPdf import QPdfDocument
    except ImportError:
        raise BookError(later("this copy of lenslate cannot open PDF files (Qt's PDF part is missing)")) from None
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QColor, QImage, QPainter
    doc = QPdfDocument(None)
    err = doc.load(path)
    if err == QPdfDocument.Error.IncorrectPassword:
        raise BookError(later("the PDF has a password"))
    if err != QPdfDocument.Error.None_ or not doc.pageCount():
        raise BookError(later("the PDF is damaged"))
    out = []
    for i in range(min(doc.pageCount(), MOST_FILES)):
        if stop():
            break
        pt = doc.pagePointSize(i)
        w, h = max(pt.width(), 1), max(pt.height(), 1)
        k = min(max(2000 / max(w, h), 1000 / min(w, h)), (40e6 / (w * h)) ** .5)          # (a long strip keeps its width)
        name = os.path.join(folder, "%06d.png" % (i + 1))
        if not os.path.exists(name):
            drawn = doc.render(i, QSize(max(1, round(pt.width() * k)), max(1, round(pt.height() * k))))
            page = QImage(drawn.size(), QImage.Format_RGB32)       # (a page without a background is transparent)
            page.fill(QColor("white"))
            p = QPainter(page)
            p.drawImage(0, 0, drawn)
            p.end()
            page.save(name + ".part", "PNG")
            os.replace(name + ".part", name)
        out.append((name, (pt.width(), pt.height())))
        if i % 20 == 0:
            progress("opening page %d of %d" % (i + 1, doc.pageCount()))
    doc.close()
    return out


def _write_pdf(path, pages):
    from PySide6.QtCore import QMarginsF, QRectF, QSizeF
    from PySide6.QtGui import QImage, QPageSize, QPainter, QPdfWriter
    w, p = QPdfWriter(path), None
    w.setResolution(144)
    for file, (pw, ph) in pages:
        w.setPageSize(QPageSize(QSizeF(pw, ph), QPageSize.Point, "", QPageSize.ExactMatch))
        w.setPageMargins(QMarginsF(0, 0, 0, 0))
        if p is None:
            p = QPainter(w)
        else:
            w.newPage()
        p.drawImage(QRectF(0, 0, w.width(), w.height()), QImage(file))
    if p is None or not p.end():
        raise BookError(later("the translated PDF could not be written"))


def _work(path, lang):
    """The folder this file's pages are in while it is worked on: the same one when the run is started again."""
    root = os.path.join(cfgmod.CACHE_DIR, "books")
    if os.path.isdir(root):
        for d in os.listdir(root):
            old = os.path.join(root, d)
            if re.fullmatch(r"[0-9a-f]{20}-[a-z-]+", d) and time.time() - os.path.getmtime(old) > KEEP_DAYS * 86400:
                shutil.rmtree(old, True)
    work = os.path.join(root, "%s-%s" % (batch.file_hash(path)[:20], lang))
    for d in ("in", "out"):
        os.makedirs(os.path.join(work, d), exist_ok=True)
    os.utime(work)
    return work


def _draw_pages(work, name, lang, run):
    """Translate every picture in <work>/in. {picture's file name: its translated file}"""
    src, out = os.path.join(work, "in"), os.path.join(work, "out")
    s = run([src], out, lang=lang, place=name)
    done = {}
    for f in os.listdir(src):
        new = os.path.join(out, batch.output_names(f, lang)[0])
        if os.path.exists(new):
            done[f] = new
    if s["failed"] and not done:
        raise BookError(s["failed"][0][1])
    if s.get("lines") and s.get("silent") == s["lines"] and not s["stopped"]:
        shutil.rmtree(work, True)                  # (or the next run would take these pages as done)
        raise BookError(later("the translator gave no answer"))
    return s, done


def _comic(path, dst, lang, run, progress, stop):
    """A file of pages: every picture translated, everything else in it as it was. (summary, the new file)"""
    ext, work = os.path.splitext(path)[1].lower(), _work(path, lang)
    src, name = os.path.join(work, "in"), os.path.splitext(os.path.basename(path))[0]
    if ext == ".pdf":
        pages = _pdf_pages(path, src, progress, stop)
        s, done = _draw_pages(work, name, lang, run)
        if not s["stopped"] and not stop():
            with writing(dst) as part:
                _write_pdf(part, [(done.get(os.path.basename(f), f), size) for f, size in pages])
    elif zipfile.is_zipfile(path):
        z, infos = zip_items(path)
        with z:
            pages = {}
            for n, i in enumerate(sorted((i for i in infos if is_picture(i.filename)), key=lambda i: natural(i.filename)), 1):
                pages[i.filename] = "%06d%s" % (n, os.path.splitext(i.filename)[1].lower())
                to = os.path.join(src, pages[i.filename])
                if not os.path.exists(to):
                    with z.open(i) as a, open(to + ".part", "wb") as b:
                        shutil.copyfileobj(a, b)
                    os.replace(to + ".part", to)
            if not pages:
                raise BookError(later("there are no pictures in it"))
            s, done = _draw_pages(work, name, lang, run)
            if not s["stopped"] and not stop():
                with writing(dst) as part, zipfile.ZipFile(part, "w") as out:
                    for i in infos:
                        new = done.get(pages.get(i.filename))
                        out.writestr(_info(i), _bytes(new) if new else z.read(i), _packing(i))
    else:
        # (unpacked again on each run: only a stop in the middle of it costs time twice)
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            got = list(_tar(path, tmp)) if tarfile.is_tarfile(path) else _other(path, tmp)
            if not got:
                raise BookError(later("there are no pictures in it"))
            pages, others = [], {}
            for inside, f in sorted(got, key=lambda g: natural(g[0])):
                if is_page(inside):
                    pages.append("%06d%s" % (len(pages) + 1, os.path.splitext(inside)[1].lower()))
                    os.replace(f, os.path.join(src, pages[-1]))
                elif os.path.getsize(f) < 1 << 20:          # (ComicInfo.xml: what the comic is called)
                    others[os.path.basename(inside.replace("\\", "/"))] = _bytes(f)
            if not any(map(is_picture, pages)):
                raise BookError(later("there are no pictures in it"))
        s, done = _draw_pages(work, name, lang, run)
        if not s["stopped"] and not stop():
            with writing(dst) as part, zipfile.ZipFile(part, "w", zipfile.ZIP_STORED) as out:
                for f in pages:
                    out.write(done.get(f) or os.path.join(src, f), f)
                for f, raw in others.items():
                    out.writestr(f, raw)
    if s["stopped"] or stop():
        return s
    shutil.rmtree(work, True)                      # (finished: the pages are in the new file)
    return s


def _bytes(path):
    with open(path, "rb") as f:
        return f.read()


def _info(i):
    new = zipfile.ZipInfo(i.filename, i.date_time)
    new.external_attr = i.external_attr
    return new


def _packing(i):
    return zipfile.ZIP_STORED if i.compress_type == zipfile.ZIP_STORED else zipfile.ZIP_DEFLATED


# ------------------------------------------------------------------------------------------------ text
KANA = "\u3040-\u30ff"
# (how much must be these letters: of the letters that are not English ones, and of all letters - read as Cyrillic or Chinese, the few
# accents of a Spanish file are letters as well. Kana first: read as Chinese, a Japanese file is all rare characters)
ENCODINGS = ((("cp932", "euc_jp"), KANA, .15, .05), (("cp949",), "\uac00-\ud7a3", .6, .4), (("cp1251", "koi8_r"), "\u0430-\u044f", .6, .4),
             (("gb18030", "big5"), "\u4e00-\u9fff", .6, .4))


def decode(raw):
    """The text of a file from before everything was UTF-8, too."""
    for bom, enc in ((b"\xef\xbb\xbf", "utf-8-sig"), (b"\xff\xfe", "utf-16"), (b"\xfe\xff", "utf-16")):
        if raw.startswith(bom):
            return raw.decode(enc, "replace")
    said = re.search(rb"(?:charset|encoding)\s*=\s*[\"']?([\w-]+)", raw[:2048])
    said = said[1].decode("ascii").lower() if said else ""
    for enc in ("utf-8", {"shift_jis": "cp932", "x-sjis": "cp932", "gb2312": "gb18030", "gbk": "gb18030", "euc-kr": "cp949"}.get(said, said)):
        try:
            return raw.decode(enc or "utf-8")
        except (UnicodeDecodeError, LookupError):
            pass
    best = 0, None
    for encs, letters, least, of_all in ENCODINGS:
        for enc in encs:
            try:
                text = raw.decode(enc)
            except UnicodeDecodeError:
                continue
            body = re.sub(r"[\W\d_]", "", TAG.sub("", text))
            n = len(re.findall("[%s]" % letters, body))
            share = n / max(1, len(re.sub("[a-zA-Z]", "", body)))
            if share >= least and n >= of_all * len(body) and share > best[0]:
                best = share, text
        if best[1] is not None and letters == KANA:
            break
    if best[1] is not None:
        return best[1]
    return raw.decode("cp1252", "replace")


NO_SPACE = re.compile("[%s\u3400-\u9fff\uff00-\uffef]" % ("\u3000-\u30ff"))
SENTENCE = re.compile(r"(?<=[。！？!?])(?![。！？!?」』）)\"”’])|(?<=[.!?][\"”’»)])\s+|(?<=[.!?…])\s+|(?<=[。！？!?][」』）])")


def pieces(text, most=None):
    """A paragraph in parts a translator can take: whole sentences, up to about 160 letters (240 for Latin ones), or `most`."""
    most = most or (160 if NO_SPACE.search(text) else 240)
    out = []
    for s in (s for s in SENTENCE.split(text) if s and s.strip()):
        if out and len(out[-1]) + len(s) <= most:
            out[-1] = join(out[-1], s)
        else:
            out.append(s.strip())
    return out


def join(a, b):
    a, b = a.strip(), b.strip()
    return a + b if not a or not b or NO_SPACE.match(a[-1]) and NO_SPACE.match(b[0]) else a + " " + b


READING = re.compile("(?<=[\u3005\u4e00-\u9fff])[(（][\u3041-\u3096\u30a1-\u30faー・]+[)）]")


def without_readings(text):
    """How a word is read, in brackets after it: 淡泊（たんばく）. Translators took it for more words ("the tanbaku treatment")."""
    return READING.sub("", text)


AT_ONCE = 32                    # paragraphs in one go: 3.7 times as fast as one by one with the small models (2026-12-30)


def model_for(kind=None):
    """(translator, language model) for files and pasted text: [books] translator says "natural" (a language model that is
    here and knows the languages) or "same" (as set on the Translate page). kind: asked for on the command line."""
    import hwcheck
    import models
    now, model = kind or cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model")
    if not kind and cfgmod.get("books.translator") == "natural":
        best, here = hwcheck.book_model()
        if here:
            return "llm", best
    m = models.find(model)
    return ("mt" if now == "llm" and m is not None and not m.installed() else now), model


class Lines:
    """Translates paragraphs. A file is gone through twice: first the paragraphs are only collected (counting), then run()
    translates them many at a time, then they are put in. `many(texts)`: their translations, None for one that failed;
    `wants(text)`: is it in the language to translate? A language model (`many.long`) gets bigger pieces, one at a time, and
    `many.start(texts)` says that a new file begins; `many.partial`: texts of which only some sentences are translated."""

    def __init__(self, many, wants, stop=lambda: False, progress=print):
        self.many, self.wants, self.stop, self.progress = many, wants, stop, progress
        self.long = getattr(many, "long", False)
        self.counting, self.total, self.missing, self.need, self.got = True, 0, 0, {}, {}

    def run(self):
        self.counting, need = False, list(self.need)
        getattr(self.many, "start", lambda _texts: None)(need)
        step = 1 if self.long else AT_ONCE
        for i in range(0, len(need), step):
            if self.stop():
                return
            self.progress("[%d/%d] %s" % (i + 1, len(need), need[i][:60]))
            part = need[i:i + step]
            self.got.update(zip(part, self.many(part)))
        if need and all(v is None for v in self.got.values()) and not self.stop():
            raise BookError(later("the translator gave no answer"))

    def __call__(self, text):
        """The translation of a paragraph; None: it stays as it is."""
        flat = without_readings(re.sub(r"\s*\n\s*", " ", text).strip())
        if not flat or not re.search(r"\w", flat) or not self.wants(flat):
            return None
        most = prose.PIECE[0 if NO_SPACE.search(flat) else 1] if self.long else None
        parts = [(p, self.wants(p)) for p in pieces(flat, most)]
        if self.counting:
            self.total += 1
            self.need.update((p, 1) for p, w in parts if w)
            return None
        out = ""
        for p, w in parts:
            tr = self.got.get(p) if w else p
            self.missing += tr is None or p in getattr(self.many, "partial", ())
            out = join(out, p if tr is None else tr)
        return out


TAG = re.compile(r"<!--.*?-->|<!\[CDATA\[.*?\]\]>|<\?.*?\?>|<(?:[^<>\"']|\"[^\"]*\"|'[^']*')*>", re.S)
NAME = re.compile(r"</?\s*([\w:.-]+)")
NOTE = re.compile(r"\s*[\[(（［]?(?:\d+|[*†‡※]+)[\])）］]?\s*")
# markup inside a paragraph; every other tag ends one
INLINE = frozenset("a abbr acronym b bdi bdo big cite code del dfn em emphasis font i img image ins kbd label mark q rb rtc ruby s "
                   "samp small span strike strong style sub sup time tt u var wbr rt rp style-inline "
                   "text:span text:a text:s text:ruby text:ruby-base text:ruby-text text:bookmark text:bookmark-start "
                   "text:bookmark-end text:soft-page-break".split())
DROP = frozenset(("rt", "rp", "text:ruby-text"))                   # how a word is read: it is not said twice
SKIP = frozenset(("script", "style", "pre", "svg", "math", "head", "binary", "textarea", "description",
                  "office:automatic-styles", "office:font-face-decls", "text:tracked-changes"))


def markup(text, lines, word=False):
    """The same HTML / XML with its paragraphs translated. Tags stay as they are, letter for letter. word: a DOCX part,
    where text is only what stands in <w:t>."""
    parts, at, para, skip, drop, out_t, mark = [], 0, [], None, None, not word, 0

    def end():
        """The paragraph is over: its translation goes where its first words were."""
        real = [i for i, keep in para if keep]
        joined = html.unescape("".join(parts[i] for i in real))
        tr = lines(joined) if joined.strip() else None
        if tr is not None:
            # where most of the text was: not in the big first letter or the bold first word
            main = max(real, key=lambda i: len(parts[i].strip()))
            lead = "" if word else re.match(r"\s*", parts[main]).group()
            for i, keep in para:
                if keep is not None:
                    parts[i] = ""
            parts[main] = lead + html.escape(tr, quote=False)
        para.clear()
    for m in [*TAG.finditer(text), None]:
        chunk = text[at:m.start() if m else len(text)]
        if chunk:
            parts.append(chunk)
            if skip is None and out_t:
                # None: the number of a footnote, which stays with its link
                para.append((len(parts) - 1, None if mark and NOTE.fullmatch(chunk) else drop is None))
        if m is None:
            break
        at, tag = m.end(), m.group()
        parts.append(tag)
        name = NAME.match(tag)
        if not name:
            continue
        name, closing, alone = name[1].lower(), tag.startswith("</"), tag.endswith("/>")
        if skip is not None:
            if closing and name == skip:
                skip = None
            continue
        if word:
            if name == "w:t":
                out_t = not closing and not alone
            elif name in ("w:p", "w:br", "w:tab", "w:txbxcontent"):
                end()
            continue
        if name in SKIP and not closing and not alone:
            end()
            skip = name
        elif name in DROP:
            drop = None if closing or alone else name
        elif name in ("ruby", "text:ruby", "rb"):
            drop = None                                  # (HTML may leave </rt> out)
        elif name in ("a", "sup", "text:a"):
            mark = max(0, mark + (-1 if closing else 0 if alone else 1))
        elif name not in INLINE:
            end()
            drop = None
    end()
    return "".join(parts)


def _language(text, lang):
    """What the file says its language is."""
    text = re.sub(r"<(?:\w+:)?html\b[^>]*>", lambda m: re.sub(r"(\blang=)([\"'])[^\"']*\2", r"\g<1>\g<2>%s\g<2>" % lang, m[0]),
                  text, count=1, flags=re.I)
    return re.sub(r"(<dc:language[^>]*>)[^<]*(</dc:language>)", r"\g<1>%s\g<2>" % lang, text)


def aozora(text):
    """Aozora Bunko's marks in Japanese text files: how a word is read, and notes for the typesetter."""
    text = re.sub(r"［＃[^］\n]*］", "", text)
    text = re.sub(r"｜([^《｜\n]+)《[^》\n]*》", r"\1", text)
    return re.sub("(?<=[\u3005\u4e00-\u9fff])《[%s]+》" % KANA, "", text)          # (a title in 《》 stands alone and stays)


def plain(text, lines, md=False):
    """A text file: a line is a paragraph, but English text broken at a fixed width is put together first."""
    nl = "\r\n" if "\r\n" in text else "\n"
    text = aozora(text.replace("\r\n", "\n"))
    out, code = [], False
    for block in re.split(r"(\n[ \t]*\n+)", text):
        rows = block.split("\n")
        broken = len(rows) > 2 and not NO_SPACE.search(block) and all(45 <= len(r) <= 90 for r in rows[:-1]) \
            and not any(re.match(r"\s*([#>|*+-]|\d+[.)])\s", r) for r in rows)
        got = []
        for r in ([" ".join(r.strip() for r in rows)] if broken else rows):
            if md and r.lstrip().startswith("```"):
                code = not code
            head = re.match(r"\s*(?:(?:#+|[-*+>]|\d+[.)])\s+)?" if md else r"\s*", r).group()
            tr = None if code else lines(r[len(head):])
            got.append(r if tr is None else head + tr)
        out.append("\n".join(got))
    return "".join(out).replace("\n", nl)


MARKS = re.compile(r"<[^>\n]*>|\{\\[^}\n]*\}")


def _spoken(text, lines, br):
    """The words of one subtitle, its marks at the start and the end kept. One long line becomes two."""
    rows = text.split(br)
    if len(rows) > 1 and all(re.match(r"(?:%s)*\s*[-–—‐－]" % MARKS.pattern, r) for r in rows):      # two people speak
        return br.join(_spoken(r, lines, br) for r in rows)
    lead = re.match(r"(?:%s)*\s*(?:[-–—‐－]\s*)?" % MARKS.pattern, text).group()
    tail = re.search(r"(?:%s)*$" % MARKS.pattern, text[len(lead):]).group()
    words = ""
    for r in MARKS.sub("", text[len(lead):len(text) - len(tail)]).split(br):
        words = join(words, r)
    tr = lines(words)
    if tr is None:
        return text
    if len(tr) > 42 and " " in tr and not lead.strip().endswith(tuple("-–—‐－")):
        cut = min((m.start() for m in re.finditer(" ", tr)), key=lambda i: abs(i - len(tr) / 2))
        tr = tr[:cut] + br + tr[cut + 1:]
    return lead + tr + tail


def subtitles(text, lines):
    """SRT and VTT: only the lines under a time are text."""
    nl = "\r\n" if "\r\n" in text else "\n"
    out, cue = [], None
    for r in text.replace("\r\n", "\n").split("\n") + [""]:
        if cue is not None and r.strip():
            cue.append(r)
            continue
        if cue:
            out.append(_spoken("\n".join(cue), lines, "\n"))
        cue = [] if "-->" in r else None
        out.append(r)
    return "\n".join(out[:-1]).replace("\n", nl)


def ass(text, lines):
    out = []
    for r in text.split("\n"):
        end = "\r" if r.endswith("\r") else ""
        p = r.rstrip("\r").split(",", 9)
        drawing = len(p) == 10 and re.search(r"\\p[1-9]", p[9])
        if r.startswith("Dialogue:") and len(p) == 10 and not drawing:
            p[9] = _spoken(p[9].replace("\\n", "\\N"), lines, "\\N")
            r = ",".join(p) + end
        out.append(r)
    return "\n".join(out)


def _zipped(path, lines, lang):
    """EPUB, DOCX and ODT are ZIPs with markup inside. A function that gives the new file's bytes; called twice (see
    Lines): first it counts."""
    ext = os.path.splitext(path)[1].lower()
    z, infos = zip_items(path)
    with z:
        names = {i.filename for i in infos}
        if "META-INF/encryption.xml" in names:
            locked = re.findall(r"CipherReference[^>]*URI=[\"']([^\"']+)", decode(z.read("META-INF/encryption.xml")))
            if any(not re.search(r"\.(otf|ttf|woff2?|ttc|eot)$", u, re.I) for u in locked) or "META-INF/rights.xml" in names:
                raise BookError(later("this e-book has copy protection (DRM), so it cannot be opened"))
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as new:
            for i in infos:
                name, raw = i.filename.lower(), z.read(i)
                if ext == ".docx":
                    text = re.fullmatch(r"word/(document|header\d*|footer\d*|footnotes|endnotes)\.xml", name)
                elif ext == ".odt":
                    text = name in ("content.xml", "styles.xml")
                else:
                    text = name.endswith((".xhtml", ".html", ".htm", ".ncx"))
                if text:
                    raw = _language(markup(decode(raw), lines, ext == ".docx"), lang).encode("utf-8")
                    raw = re.sub(rb"^(<\?xml[^>]*encoding=)([\"'])[^\"']*\2", rb"\1\2utf-8\2", raw)
                elif ext == ".epub" and not NO_SPACE_TARGET(lang) and name.endswith((".css", ".opf")):
                    # (columns from top to bottom, pages from right to left: not for other letters)
                    t = re.sub(r"((?:-\w+-)?writing-mode\s*:\s*)(vertical-rl|tb-rl)", lambda m: m[1] + (
                        "horizontal-tb" if m[2] == "vertical-rl" else "lr-tb"), decode(raw))
                    raw = _language(re.sub(r"\s+page-progression-direction=([\"'])rtl\1", "", t), lang).encode("utf-8")
                elif ext == ".epub" and name.endswith(".opf"):
                    raw = _language(decode(raw), lang).encode("utf-8")
                new.writestr(_info(i), raw, _packing(i))
    return out.getvalue()


def NO_SPACE_TARGET(lang):
    return lang in ("ja", "zh", "zh-hant")


def is_picture_book(path):
    """An EPUB of pages that are pictures: hardly any text for the pages it has."""
    z, infos = zip_items(path)
    with z:
        pages = [i for i in infos if re.search(r"\.x?html?$", i.filename, re.I)]
        pictures = sum(is_picture(i.filename) for i in infos)
        letters = sum(len(re.sub(r"\s", "", TAG.sub("", re.sub(r"(?s)<head.*?</head>", "", decode(z.read(i)))))) for i in pages)
    return pictures >= 3 and pictures >= .5 * len(pages) and letters < 60 * max(1, len(pages))


# ------------------------------------------------------------------------------------------------ a file
def target_name(path, lang, out=None):
    """Where the translation goes: Book.epub -> Book.en.epub, beside it or in `out`."""
    stem, ext = os.path.splitext(os.path.basename(path))
    ext = {".cbr": ".cbz", ".rar": ".cbz", ".cb7": ".cbz", ".7z": ".cbz", ".cbt": ".cbz"}.get(ext.lower(), ext)
    return os.path.join(out or os.path.dirname(os.path.abspath(path)), "%s.%s%s" % (stem, lang, ext))


def translate(path, out=None, lang=None, many=None, wants=None, run=batch.run, progress=print, stop=lambda: False):
    """One file. `many`, `wants` and `run` are injectable (the tests have no models).
    {"out": the new file or None, "stopped": bool, "count": pages or paragraphs, "missing": how many stayed as they were}"""
    import langs
    import textflow as tf
    ext = os.path.splitext(path)[1].lower()
    if ext not in ALL:
        raise BookError(later("lenslate does not know this kind of file"))
    if not os.path.isfile(path):
        raise BookError(later("the file is not there"))
    lang = lang or langs.target_code(cfgmod.get("translator.language"))
    dst = free(target_name(path, lang, out))
    os.makedirs(os.path.dirname(dst), exist_ok=True)
    if ext in PICTURES or ext == ".epub" and is_picture_book(path):
        s = _comic(path, dst, lang, lambda *a, **k: run(*a, progress=progress, stop=stop, **k), progress, stop)
        stopped = s["stopped"] or stop()
        return {"out": None if stopped else dst, "stopped": stopped, "count": s["total"], "missing": len(s["failed"]) + s.get("silent", 0)}
    if os.path.getsize(path) > MOST_ONE:
        raise BookError(later("the file is too big"))
    lines = Lines(many, wants or tf.wants_translation, stop, progress)
    if ext in (".epub", ".docx", ".odt"):
        def make():
            return _zipped(path, lines, lang)
    else:
        with open(path, "rb") as f:
            text = decode(f.read())

        def make():
            if ext in (".srt", ".vtt"):
                new = subtitles(text, lines)
            elif ext in (".ass", ".ssa"):
                new = ass(text, lines)
            elif ext in (".txt", ".md"):
                new = plain(text, lines, ext == ".md")
            else:
                new = _language(markup(text, lines), lang)
                new = re.sub(r"(<\?xml[^>]*encoding=|<meta[^>]*charset=)([\"']?)[\w-]+", r"\g<1>\g<2>utf-8", new, count=2)
            return new.encode("utf-8")
    make()                                        # how many there are
    if not lines.total:
        raise BookError(later("there is no text in the languages you translate from"))
    lines.run()
    seenin.add("pictures", os.path.splitext(os.path.basename(path))[0], [p for p, tr in lines.got.items() if tr], where=os.path.abspath(path))
    if stop():
        return {"out": None, "stopped": True, "count": lines.total, "missing": 0}
    new = make()
    with writing(dst) as part, open(part, "wb") as f:
        f.write(new)
    return {"out": dst, "stopped": False, "count": lines.total, "missing": lines.missing}


def translator(game=None, stop=lambda: False, chosen=None):
    """(many(texts), what ends it) with the translator that is set; every line is saved, so a stopped run goes on.
    chosen: what model_for said."""
    import testbench
    import textflow as tf
    kind, model = chosen or model_for(os.environ.get("LENSLATE_TRANSLATOR"))
    tr = tf.Translator(testbench.HERE, cfgmod.cache_path(), cfgmod.get("translator.language"), model,
                       cfgmod.get("translator.ollama_url"), kind)
    if game:
        import names
        tr.set_game(names.game_id(game))
    tr.warm()
    tr.halt = stop
    long = tr.long_text() if tr.kind == "llm" else None
    failed, partial = [], set()                       # the errors since the last answer; what is only half translated
    any_done, left = False, 0                                          # pieces of this file that are still to come

    def one(text):
        """A single failed request costs its piece only; three in a row, or nothing but failures: the model is gone."""
        got = None
        try:
            got = long.translate(text)
            failed.clear()
        except Exception as e:  # noqa: BLE001 - the server's answer, a timeout, no server
            failed.append(e)
        half = got is not None and long.partial
        if got is None or half:
            other = tr.online_instead(text)
            if other:
                failed.clear()
                long.known(text, other)
                got, half = other, False
        if failed and (len(failed) >= 3 or left <= 0 and not any_done):
            raise failed[-1]
        if half:
            partial.add(text)                         # (not saved: the next run tries again)
        elif got is not None:
            tr.put(text, got)
        return got

    def in_order(texts):
        """One after the other: each piece goes with the ones before it."""
        nonlocal left, any_done
        out = []
        for t in texts:
            got = tr.get(t)
            left -= 1
            if got is not None:
                long.known(t, got)
            elif not stop():
                got = one(t)
            any_done = any_done or got is not None
            out.append(got)
        tr.save()
        return out

    def many(texts):
        if long is not None:
            return in_order(texts)
        got = {t: tr.get(t) for t in texts}
        new = [t for t in texts if got[t] is None]
        if new:
            for i, text in tr.translate_batch(new, stop=stop).items():
                got[new[i]] = text
                tr.put(new[i], text)
            tr.save()
        return [got[t] for t in texts]

    def start(texts):
        nonlocal left, any_done
        left, any_done = len(texts), False
        failed.clear()
        partial.clear()
        if long is not None:
            long.start()
    many.start, many.long, many.partial = start, long is not None, partial

    def end():
        tr.save()
        tr.stop()
    return many, end


def translate_text(text, many, wants=None, progress=print, stop=lambda: False):
    """Pasted text: its translation, with the lines and paragraphs where they were."""
    import textflow as tf
    lines = Lines(many, wants or tf.wants_translation, stop, progress)
    plain(text, lines)
    if not lines.total:
        raise BookError(later("there is no text in the languages you translate from"))
    lines.run()
    return plain(text, lines)


def text_cli(args):
    """`lenslate text [words...]`: translates the words, or what comes in on standard input. Only the translation goes to
    standard output; progress and errors go to standard error."""
    text = " ".join(args) if args else sys.stdin.buffer.read().decode("utf-8", "replace")
    os.environ.setdefault("LENSLATE_DEBUG", "0")
    end = None
    try:
        with contextlib.redirect_stdout(sys.stderr):
            import lenslate as ls
            import testbench
            ls.LOG = testbench._Log()
            many, end = translator()
            new = translate_text(text, many, progress=lambda t: print(t, flush=True))
    except BookError as e:
        print("failed: %s" % e, file=sys.stderr)
        return 1
    finally:
        if end:
            with contextlib.redirect_stdout(sys.stderr):
                end()
    sys.stdout.buffer.write(new.encode("utf-8") + (b"\n" if args else b""))
    sys.stdout.flush()
    return 0


def cli(args):
    """`lenslate book`: see the module's docstring."""
    try:
        files, o = batch.parse_args(args)
    except ValueError as e:
        print("lenslate book: %s" % e)
        return 2
    if not files:
        print(__doc__)
        return 2
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])  # noqa: F841 - pages and fonts need it
    for key, var in (("reading", "LENSLATE_READING"), ("translator", "LENSLATE_TRANSLATOR")):
        if o[key]:
            os.environ[var] = o[key]
    os.environ.setdefault("LENSLATE_DEBUG", "0")
    stopped = {"v": False}
    import signal

    def on_int(_s, _f):
        if stopped["v"]:
            raise SystemExit(130)
        stopped["v"] = True
        print("stopping (once more to stop at once) ...", flush=True)
    signal.signal(signal.SIGINT, on_int)
    signal.signal(signal.SIGTERM, on_int)
    import lenslate as ls
    import testbench
    ls.LOG = testbench._Log()
    many = end = None
    bad = 0

    def lazy(texts):
        """The translator starts at the first line: a comic has its own (batch.run)."""
        nonlocal many, end
        if many is None:
            many, end = translator(o["game"], lambda: stopped["v"], chosen)
        return many(texts)

    def start(texts):
        if many is None:
            lazy([])
        many.start(texts)
        lazy.partial = many.partial
    chosen = model_for(os.environ.get("LENSLATE_TRANSLATOR"))      # (once: a model whose download ends meanwhile changes nothing)
    lazy.start, lazy.long = start, chosen[0] == "llm"
    try:
        for path in files:
            if stopped["v"]:
                break
            print("file: %s" % os.path.basename(path), flush=True)
            try:
                r = translate(path, o["out"], many=lazy, stop=lambda: stopped["v"], progress=lambda t: print(t, flush=True),
                              run=lambda *a, **k: batch.run(*a, game=o["game"], **k))
            except Exception as e:  # noqa: BLE001 - one bad file must not stop the others
                bad += 1
                print("failed: %s: %s" % (os.path.basename(path), e), flush=True)
                continue
            if r["out"]:
                print("saved: %s%s" % (r["out"], " (%d not translated)" % r["missing"] if r["missing"] else ""), flush=True)
    finally:
        if end:
            end()
    return 1 if bad else 0
