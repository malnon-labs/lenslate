"""Comic files, e-books, documents and subtitles into a translated copy (books.py). No models: "translating" puts EN( ) round
the words, and every other picture turns red."""
import io
import os
import shutil
import tarfile
import tempfile
import unittest
import zipfile
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import batch
import books
import config as cfgmod
import seenin
from PySide6.QtGui import QColor, QGuiApplication, QImage
from PySide6.QtWidgets import QApplication


def one(texts):
    return ["EN(%s)" % t for t in texts]


def japanese(text):
    return any("\u3040" <= c <= "\u9fff" for c in text)


def picture(colour="white", ext="PNG", size=(60, 90)):
    from PySide6.QtCore import QBuffer, QByteArray
    im = QImage(*size, QImage.Format_RGB32)
    im.fill(QColor(colour))
    data = QByteArray()
    b = QBuffer(data)
    b.open(QBuffer.WriteOnly)
    im.save(b, ext)
    return bytes(data)


def red(paths, out, lang="en", progress=None, stop=lambda: False, place=None):
    """Stands in for batch.run: draws each page red."""
    n = 0
    files = batch.collect(paths)
    for src, rel in files:
        if stop():
            break
        with open(os.path.join(out, batch.output_names(rel, lang)[0]), "wb") as f:
            f.write(picture("red", "JPEG" if rel.endswith("jpg") else "PNG"))
        n += 1
    return {"done": n, "failed": [], "stopped": n < len(files), "total": len(files)}


def silent(*a, **k):
    return {**_red(*a, **k), "lines": 5, "silent": 5}


_red = red


def colour(raw):
    c = QImage.fromData(raw).pixelColor(5, 5)
    return "red" if c.red() > 200 and c.green() < 60 else "white" if c.green() > 200 else c.name()


class Files(unittest.TestCase):
    def setUp(self):
        self.app = QGuiApplication.instance() or QApplication(["t"])
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.addCleanup(shutil.rmtree, os.path.join(cfgmod.CACHE_DIR, "books"), True)
        self.addCleanup(shutil.rmtree, seenin.folder(), True)

    def file(self, name, data):
        path = os.path.join(self.dir, name)
        with open(path, "wb") as f:
            f.write(data if isinstance(data, bytes) else data.encode("utf-8"))
        return path

    def zip(self, name, files):
        b = io.BytesIO()
        with zipfile.ZipFile(b, "w") as z:
            for n, d in files:
                z.writestr(n, d, zipfile.ZIP_STORED if n == "mimetype" else zipfile.ZIP_DEFLATED)
        return self.file(name, b.getvalue())

    def go(self, path, **more):
        said = []
        r = books.translate(path, lang="en", many=one, wants=japanese, run=red, progress=said.append, **more)
        self.said = said
        return r

    def text(self, name, data):
        r = self.go(self.file(name, data))
        with open(r["out"], encoding="utf-8", newline="") as f:
            return f.read()


class Comics(Files):
    PAGES = [("p/page10.png", picture()), ("p/page2.jpg", picture(ext="JPEG")), ("ComicInfo.xml", b"<ComicInfo/>")]

    def names(self, path):
        with zipfile.ZipFile(path) as z:
            return {n: z.read(n) for n in z.namelist()}

    def test_a_cbz_comes_back_with_its_pages_drawn_and_the_rest_as_it_was(self):
        r = self.go(self.zip("Book 1.cbz", self.PAGES))
        self.assertEqual((os.path.basename(r["out"]), r["count"]), ("Book 1.en.cbz", 2))
        got = self.names(r["out"])
        self.assertEqual(list(got), [n for n, _d in self.PAGES])
        self.assertEqual([colour(got[n]) for n in ("p/page10.png", "p/page2.jpg")], ["red", "red"])
        self.assertEqual(got["ComicInfo.xml"], b"<ComicInfo/>")
        self.assertEqual(os.listdir(os.path.join(cfgmod.CACHE_DIR, "books")), [])          # (its pages are put away)

    def test_a_stopped_comic_keeps_its_pages_and_writes_nothing(self):
        path = self.zip("a.cbz", self.PAGES)
        r = self.go(path, stop=lambda: True)
        self.assertEqual((r["out"], r["stopped"], sorted(os.listdir(self.dir))), (None, True, ["a.cbz"]))
        self.assertEqual(len(os.listdir(os.path.join(cfgmod.CACHE_DIR, "books"))), 1)
        self.assertTrue(self.go(path)["out"])

    def test_names_in_an_archive_never_leave_the_folder(self):
        r = self.go(self.zip("evil.cbz", [("../../out.png", picture()), ("/tmp/x.png", picture())]))
        self.assertEqual(r["count"], 2)
        self.assertEqual(sorted(os.listdir(self.dir)), ["evil.cbz", "evil.en.cbz"])
        self.assertFalse(os.path.exists(os.path.join(self.dir, "..", "..", "out.png")))

    def test_a_cbt_and_a_7z_become_a_cbz_in_page_order(self):
        path = os.path.join(self.dir, "t.cbt")
        with tarfile.open(path, "w") as t:
            for n, d in self.PAGES:
                i = tarfile.TarInfo(n)
                i.size = len(d)
                t.addfile(i, io.BytesIO(d))
        r = self.go(path)
        self.assertTrue(r["out"].endswith("t.en.cbz"))
        self.assertEqual(sorted(self.names(r["out"])), ["000001.jpg", "000002.png", "ComicInfo.xml"])      # (page2 before page10)
        if shutil.which("7z"):
            import subprocess
            src = tempfile.mkdtemp(dir=self.dir)
            for n, d in self.PAGES:
                with open(os.path.join(src, os.path.basename(n)), "wb") as f:
                    f.write(d)
            subprocess.run(["7z", "a", os.path.join(self.dir, "s.cb7"), "."], cwd=src, stdout=subprocess.DEVNULL, check=True)
            self.assertEqual(sorted(self.names(self.go(os.path.join(self.dir, "s.cb7"))["out"])), ["000001.jpg", "000002.png", "ComicInfo.xml"])
            with open(os.path.join(self.dir, "s.cb7"), "rb") as f:
                cut = self.file("cut.cb7", f.read()[:-60])
            with self.assertRaises(books.BookError):                      # (never a part of a comic as if it were all)
                self.go(cut)
            with mock.patch.object(books, "MOST_BYTES", 10), self.assertRaisesRegex(books.BookError, "too big"):
                self.go(os.path.join(self.dir, "s.cb7"))

    def test_a_file_that_is_there_is_never_written_over(self):
        mine = self.file("a.en.txt", "mine")
        r = self.go(self.file("a.txt", "はい"))
        self.assertEqual(os.path.basename(r["out"]), "a.en-2.txt")
        with open(mine) as f:
            self.assertEqual(f.read(), "mine")

    def test_a_page_of_another_kind_keeps_its_place(self):
        path = os.path.join(self.dir, "g.cbt")
        with tarfile.open(path, "w") as t:
            for n, d in (("1.png", picture()), ("2.gif", b"GIF89a"), ("3.png", picture())):
                i = tarfile.TarInfo(n)
                i.size = len(d)
                t.addfile(i, io.BytesIO(d))
        self.assertEqual(sorted(self.names(self.go(path)["out"])), ["000001.png", "000002.gif", "000003.png"])

    def test_a_translator_without_an_answer_is_not_a_finished_comic(self):
        with mock.patch.dict(globals(), red=lambda *a, **k: {**silent(*a, **k)}), self.assertRaisesRegex(books.BookError, "no answer"):
            self.go(self.zip("q.cbz", self.PAGES))
        self.assertEqual(os.listdir(self.dir), ["q.cbz"])
        self.assertEqual(os.listdir(os.path.join(cfgmod.CACHE_DIR, "books")), [])

    def test_a_full_disk_leaves_nothing_behind(self):
        with mock.patch.object(books, "_bytes", side_effect=OSError("full")), self.assertRaises(OSError):
            self.go(self.zip("f.cbz", self.PAGES))
        self.assertEqual(os.listdir(self.dir), ["f.cbz"])

    def test_odd_numbers_in_names(self):
        self.assertEqual(sorted(["10²3.png", "2.png"], key=books.natural), ["2.png", "10²3.png"])

    def test_without_a_program_for_rar_it_says_what_to_do(self):
        with mock.patch("shutil.which", lambda n: None), self.assertRaisesRegex(books.BookError, "7-Zip"):
            self.go(self.file("x.cbr", b"Rar!\x1a\x07\x01\x00"))

    def test_a_pdf_comes_back_as_a_pdf_of_the_same_size(self):
        try:
            from PySide6.QtPdf import QPdfDocument
        except ImportError:
            self.skipTest("Qt without its PDF part")
        src = os.path.join(self.dir, "white.png")
        with open(src, "wb") as f:
            f.write(picture())
        path = os.path.join(self.dir, "m.pdf")
        books._write_pdf(path, [(src, (300, 450)), (src, (450, 300))])
        r = self.go(path)
        d = QPdfDocument(None)
        d.load(r["out"])
        self.assertEqual([(round(d.pagePointSize(i).width()), round(d.pagePointSize(i).height())) for i in range(d.pageCount())],
                         [(300, 450), (450, 300)])
        from PySide6.QtCore import QSize
        self.assertGreater(d.render(1, QSize(45, 30)).pixelColor(9, 9).red(), 200)
        self.assertLess(d.render(1, QSize(45, 30)).pixelColor(9, 9).green(), 60)

    def test_an_epub_of_pictures_is_a_comic_and_stays_an_epub(self):
        pages = [("mimetype", "application/epub+zip")]
        for i in range(4):
            pages += [("p%d.xhtml" % i, '<html><head><title>巻一</title></head><body><img src="%d.png"/></body></html>' % i),
                      ("%d.png" % i, picture())]
        got = self.names(self.go(self.zip("m.epub", pages))["out"])
        self.assertEqual((list(got)[0], colour(got["2.png"])), ("mimetype", "red"))
        self.assertIn(b"<title>", got["p1.xhtml"])


class Text(Files):
    def test_text_lines_and_reading_marks(self):
        self.assertEqual(self.text("a.txt", "猫《ねこ》がいる。\r\n\r\nHello\r\n　｜黒い犬《くろいいぬ》［＃改行］\r\n《ハムレット》を読む\r\n"),
                         "EN(猫がいる。)\r\n\r\nHello\r\n　EN(黒い犬)\r\nEN(《ハムレット》を読む)\r\n")

    def test_old_encodings(self):
        for enc in ("cp932", "utf-16", "euc_jp"):
            self.assertEqual(self.text("a.txt", "これは古いファイルです。\n名前はまだない。".encode(enc)),
                             "EN(これは古いファイルです。)\nEN(名前はまだない。)", enc)
        self.assertEqual(books.decode("Привет, как дела? Всё хорошо.".encode("cp1251")), "Привет, как дела? Всё хорошо.")
        self.assertEqual(books.decode("안녕하세요 반갑습니다".encode("cp949")), "안녕하세요 반갑습니다")
        self.assertEqual(books.decode("我们今天去公园玩，天气很好。".encode("gb18030")), "我们今天去公园玩，天气很好。")

    def test_western_files_from_before_utf8_are_not_russian(self):
        for text in ("¿Dónde está el niño? Mañana será otro día, señor.", "Où êtes-vous allé cet été, à la forêt ?", "Não há ninguém aqui, só você.",
                     "Schöne Grüße aus München, über alle Straßen."):
            self.assertEqual(books.decode(text.encode("cp1252")), text)

    def test_the_translation_goes_where_most_of_the_text_was(self):
        def go(html):
            lines = books.Lines(one, japanese, progress=lambda t: None)
            books.markup(html, lines)
            lines.run()
            return books.markup(html, lines)
        self.assertEqual(go('<p><a href="#1"><sup>1</sup></a>これは注です。</p>'), '<p><a href="#1"><sup>1</sup></a>EN(これは注です。)</p>')
        self.assertEqual(go('<p><span class="big">む</span>かしむかし。</p>'), '<p><span class="big"></span>EN(むかしむかし。)</p>')
        self.assertEqual(go('<p><span>3</span>人がいた。</p>'), '<p><span></span>EN(3人がいた。)</p>')
        self.assertEqual(go('<p><ruby>猫<rt>ねこ</ruby>だ。</p><p>はい</p>'), '<p><ruby><rt></ruby>EN(猫だ。)</p><p>EN(はい)</p>')

    def test_readings_in_brackets_are_left_out(self):
        self.assertEqual(self.text("r.txt", "例に似ぬ淡泊（たんばく）な処置\n犬（ポチという名）だ\nこれ（はい）"),
                         "EN(例に似ぬ淡泊な処置)\nEN(犬（ポチという名）だ)\nEN(これ（はい）)")

    def test_many_paragraphs_at_once_and_each_only_once(self):
        asked = []
        r = books.translate(self.file("m.txt", "はい\n" * 5 + "\n".join("猫%d" % i for i in range(40))), lang="en", wants=japanese,
                            many=lambda ts: asked.append(len(ts)) or one(ts), progress=lambda t: None)
        self.assertEqual((asked, r["count"], r["missing"]), ([32, 9], 45, 0))

    def test_english_broken_at_a_fixed_width_is_one_paragraph(self):
        rows = ["It was the best of times, it was the worst of times, it was", "the age of wisdom, it was the age of foolishness, it was the", "epoch."]
        path = self.file("a.txt", "\n".join(rows) + "\n\nEnd.")
        r = books.translate(path, lang="ja", many=one, wants=lambda t: True, progress=lambda t: None)
        with open(r["out"], encoding="utf-8") as f:
            self.assertEqual(f.read(), "EN(%s)\n\nEN(End.)" % " ".join(rows))

    def test_markdown_keeps_its_marks_and_code(self):
        self.assertEqual(self.text("a.md", "# 題名\n- 一つ\n```\nコード\n```\n"), "# EN(題名)\n- EN(一つ)\n```\nコード\n```\n")

    def test_long_paragraphs_go_in_whole_sentences(self):
        long = "これは長い文です。" * 40
        got = books.pieces(long)
        self.assertTrue(all(len(p) <= 160 and p.endswith("。") for p in got))
        self.assertEqual("".join(got), long)
        self.assertEqual(books.pieces("「行くぞ！」と彼は言った。"), ["「行くぞ！」と彼は言った。"])

    def test_subtitles(self):
        srt = "1\n00:00:01,000 --> 00:00:02,000\n<i>おはよう\nございます</i>\n\n2\n00:00:03,000 --> 00:00:04,000\nOK\n"
        self.assertEqual(self.text("a.srt", srt), srt.replace("おはよう\nございます", "EN(おはようございます)"))
        two = "1\n00:00:01,000 --> 00:00:02,000\n- 誰だ？\n- 俺だよ。\n"
        self.assertEqual(self.text("b.srt", two), two.replace("誰だ？", "EN(誰だ？)").replace("俺だよ。", "EN(俺だよ。)"))
        a = "[Events]\nDialogue: 0,0:00:01.00,0:00:02.00,D,,0,0,0,,{\\an8}はい、\\Nそう\nDialogue: 0,0:00:01.00,0:00:02.00,D,,0,0,0,,{\\p1}m 0 0 l 1 1\n"
        self.assertEqual(self.text("a.ass", a), a.replace("はい、\\Nそう", "EN(はい、そう)"))

    def test_html_keeps_every_tag(self):
        page = ('<!DOCTYPE html><html lang="ja"><head><meta charset="shift_jis"><title>題</title><style>p{color:red}</style></head><body>'
                '<p class="a">今日は<b>いい</b>&amp;<ruby>天気<rp>(</rp><rt>てんき</rt><rp>)</rp></ruby>です。</p><script>var 猫=1<2;</script>'
                '<p>はい<br/>いいえ</p><p>Hi</p></body></html>')
        got = self.text("a.html", page.encode("cp932"))
        self.assertIn('<html lang="en">', got)
        self.assertIn('charset="utf-8"', got)
        self.assertIn('<p class="a"><b></b>EN(今日はいい&amp;天気です。)<ruby><rp></rp><rt></rt><rp></rp></ruby></p>', got)
        self.assertIn("<script>var 猫=1<2;</script><p>EN(はい)<br/>EN(いいえ)</p><p>Hi</p>", got)

    def test_an_ebook(self):
        path = self.zip("n.epub", [("mimetype", "application/epub+zip"),
                                   ("c.opf", '<package><metadata><dc:language>ja</dc:language></metadata><spine page-progression-direction="rtl"/></package>'),
                                   ("s.css", "html{-epub-writing-mode: vertical-rl; writing-mode:vertical-rl}"),
                                   ("1.xhtml", '<?xml version="1.0" encoding="utf-8"?><html xml:lang="ja" lang="ja"><body><p>%s</p></body></html>' % ("吾輩は猫である。" * 30)),
                                   ("cover.jpg", picture(ext="JPEG"))])
        r = self.go(path)
        with zipfile.ZipFile(r["out"]) as z:
            self.assertEqual(z.infolist()[0].filename, "mimetype")
            self.assertEqual(z.infolist()[0].compress_type, zipfile.ZIP_STORED)
            page, css, opf = (z.read(n).decode() for n in ("1.xhtml", "s.css", "c.opf"))
        self.assertIn("EN(吾輩は猫である。", page)
        self.assertIn('xml:lang="en" lang="en"', page)
        self.assertNotIn("vertical", css)
        self.assertNotIn("rtl", opf)
        self.assertIn(">en<", opf)
        self.assertEqual(seenin.places()[0][:2], ("pictures", "n"))

    def test_pasted_text(self):
        self.assertEqual(books.translate_text("はい\n\nOK\nいいえ", one, japanese, lambda t: None), "EN(はい)\n\nOK\nEN(いいえ)")
        with self.assertRaisesRegex(books.BookError, "no text"):
            books.translate_text("Hello", one, japanese, lambda t: None)
        with self.assertRaisesRegex(books.BookError, "no answer"):
            books.translate_text("はい", lambda ts: [None for _t in ts], japanese, lambda t: None)

    def test_an_ebook_with_copy_protection_is_refused(self):
        path = self.zip("d.epub", [("META-INF/encryption.xml", '<e><CipherReference URI="1.xhtml"/></e>'), ("1.xhtml", b"\x00\x01")])
        with self.assertRaisesRegex(books.BookError, "copy protection"):
            self.go(path)

    def test_a_word_document(self):
        body = ('<w:document><w:body><w:p><w:pPr><w:tabs><w:tab/></w:tabs></w:pPr><w:r><w:t>これは</w:t></w:r><w:r><w:rPr><w:b/></w:rPr>'
                '<w:t xml:space="preserve">本 です</w:t></w:r></w:p><w:p><w:r><w:t>OK</w:t></w:r></w:p></w:body></w:document>')
        r = self.go(self.zip("d.docx", [("word/document.xml", body), ("word/styles.xml", "<x>本</x>")]))
        with zipfile.ZipFile(r["out"]) as z:
            got, styles = z.read("word/document.xml").decode(), z.read("word/styles.xml").decode()
        self.assertIn('<w:t xml:space="preserve">EN(これは本 です)</w:t>', got)
        self.assertIn("<w:r><w:t></w:t></w:r>", got)
        self.assertIn("<w:t>OK</w:t>", got)
        self.assertEqual(styles, "<x>本</x>")

    def test_a_translation_cannot_break_the_file(self):
        r = books.translate(self.file("a.html", "<p>はい</p>"), lang="en", many=lambda ts: ["<b>a & b" for _t in ts], wants=japanese, progress=lambda t: None)
        with open(r["out"], encoding="utf-8") as f:
            self.assertEqual(f.read(), "<p>&lt;b&gt;a &amp; b</p>")

    def test_a_line_that_failed_stays_and_is_counted(self):
        r = books.translate(self.file("a.txt", "はい\nいいえ"), lang="en", many=lambda ts: [None if t == "はい" else "No" for t in ts], wants=japanese,
                            progress=lambda t: None)
        with open(r["out"], encoding="utf-8") as f:
            self.assertEqual((f.read(), r["missing"]), ("はい\nNo", 1))

    def test_nothing_to_translate_stopped_or_unknown(self):
        for name, data, why in (("a.txt", "Hello", "no text"), ("a.mobi", "x", "does not know"), ("a.epub", "x", "damaged")):
            with self.assertRaisesRegex(books.BookError, why):
                self.go(self.file(name, data))
        r = self.go(self.file("s.txt", "はい"), stop=lambda: True)
        self.assertEqual((r["out"], r["stopped"]), (None, True))
        self.assertFalse(os.path.exists(os.path.join(self.dir, "s.en.txt")))


if __name__ == "__main__":
    unittest.main()
