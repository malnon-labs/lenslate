"""Icons beside words (owner, 2026-12-30: "search all the places you can add an icon and do that")."""
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import iconpaths
import pictograms
import settingspages as sp
from tests.test_one_window import OneWindow as _Base
from PySide6.QtWidgets import QPushButton


class Table(unittest.TestCase):
    def test_every_icon_is_drawn_and_every_choice_has_one(self):
        import config as cfgmod
        import parts
        used = set(pictograms.ICONS.values()) | {v for d in pictograms.CHOICES.values() for v in d.values()}
        self.assertLessEqual(used, set(iconpaths.PATHS))
        for name in used:
            box = parts.shape(name).boundingRect()
            self.assertTrue(box.width() and box.height() and box.left() >= 0 and box.top() >= 0 and box.right() <= 24 and
                            box.bottom() <= 24, name)
        for key, icons in pictograms.CHOICES.items():
            self.assertLessEqual(set(cfgmod.BY_KEY[key].choices), set(icons), key)


class Window(_Base):
    def test_tabs_menus_headings_and_buttons_have_theirs(self):
        p = self.panel(460)
        for row in (p.media_tabs, p.settings_tabs):
            self.assertTrue(all(not b.icon().isNull() for b in row.buttons.values()))
        p.show_page("Settings")
        self.assertTrue(all(not b.icon().isNull() for b in p.settings().tab_buttons))
        for m in (p.menu_btn.menu(), p.menus[3], p.card.tools.more_btn.menu(), p.copy_sub):
            m.aboutToShow.emit()
            self.assertEqual([a.text() for a in m.actions() if not a.isSeparator() and a.icon().isNull()
                              and a.text()], [], m.title())
        p.show_page("Pictures")
        bare = [b.text() for b in p.settings().tools["pictures"].findChildren(QPushButton) if b.text() and b.icon().isNull()]
        self.assertEqual(bare, [])
        self.assertTrue(sp.pictograms.of("Languages"))


class Books(_Base):
    def test_a_file_is_chosen_translated_and_opened(self):
        from PySide6.QtWidgets import QFileDialog
        p = self.panel(460)
        p.show_page("Books")
        s = p.settings()
        with mock.patch.object(QFileDialog, "getOpenFileNames", return_value=(["/b/Tale 1.cbz"], "")) as ask:
            next(b for b in s.tools["books"].findChildren(QPushButton) if b.text() == "Choose files…").click()
        self.assertIn("*.cbz", ask.call_args[0][3])
        self.assertEqual((p.current_page(), s.book_files), ("Books", ["/b/Tale 1.cbz"]))
        self.app.processEvents()
        self.assertTrue(s.book_go.isVisible())
        s._book_all, s._book_at = list(s.book_files), -1
        for line in ("file: Tale 1.cbz", "[3/9] 000003.jpg"):
            s._book_line(line)
        self.assertEqual((s.book_bar.maximum(), s.book_bar.value(), s.book_now.text()), (9, 2, "Tale 1.cbz"))
        s.book_out = []
        s._book_line("saved: /b/Tale 1.en.cbz (2 not translated)")
        self.assertEqual(s.book_files, [])                       # (Translate after a Stop does not do it again)
        s._book_line("file: Re: x.cbr")
        s._book_line("failed: Re: x.cbr: the archive has a password")
        self.assertEqual(s.book_out, [("Tale 1.en.cbz", "/b/Tale 1.en.cbz", "2 not translated"), ("Re: x.cbr", "", "the archive has a password")])
        s.tools["books"].build()
        with mock.patch("plat.open_path") as opened:
            next(b for b in s.tools["books"].findChildren(QPushButton) if b.text() == "Open").click()
        opened.assert_called_once_with("/b/Tale 1.en.cbz")

    def test_who_translates_is_said_and_chosen_on_the_page(self):
        import config as cfgmod
        from PySide6.QtWidgets import QLabel
        from parts import Segments
        self.addCleanup(cfgmod.set, "books.translator", "natural")
        p = self.panel(460)
        p.show_page("Books")
        s = p.settings()

        def words():
            return " ".join(w.text() for w in s.tools["books"].findChildren(QLabel))
        with mock.patch("hwcheck.book_model", lambda: ("plamo-3-translate-0.8b", False)):
            s._rebuild_long()
            self.app.processEvents()
            self.assertIn("PLaMo 0.8B is not downloaded yet", words())
        with mock.patch("hwcheck.book_model", lambda: ("plamo-3-translate-0.8b", True)):
            s._rebuild_long()
            self.app.processEvents()
            self.assertIn("PLaMo 0.8B. It reads the paragraphs before", words())
        next(w for w in s.tools["books"].findChildren(Segments) if w.value() == "natural").picked.emit("same")
        for _i in range(5):
            self.app.processEvents()
        self.assertEqual(cfgmod.get("books.translator"), "same")
        self.assertIn("set on the Translate page", words())

    def test_choosing_while_a_book_runs_leaves_the_rest_of_the_page_alone(self):
        p = self.panel(460)
        p.show_page("Books")
        s = p.settings()
        s.book_proc, s._book_at = mock.Mock(), 0
        try:
            s.tools["books"].build()
            s._book_line("file: Tale.epub")
            s._book_line("[320/900] He left.")
            bar = s.book_bar
            s._rebuild_long()                                 # (what a choice and the end of a download do)
            self.assertIs(s.book_bar, bar)
            s.tools["books"].build()                          # (another setting changed)
            self.assertEqual((s.book_bar.format(), s.book_now.text()), ("320 / 900", "Tale.epub"))
        finally:
            s.book_proc = None

    def test_the_card_follows_the_settings(self):
        import config as cfgmod
        self.addCleanup(cfgmod.set, "books.translator", "natural")
        p = self.panel(460)
        p.show_page("Text")
        s = p.settings()
        with mock.patch.object(s, "_rebuild_long", wraps=s._rebuild_long) as again:
            s.rebuild_pages()                                  # (what other languages do)
            self.assertTrue(again.called)
            again.reset_mock()
            s.keep("books.translator", "same")
            self.app.processEvents()
            self.assertTrue(again.called)

    def test_the_card_follows_the_download(self):
        import time
        import models
        from PySide6.QtWidgets import QPushButton
        p = self.panel(460)
        p.show_page("Books")
        s = p.settings()

        def button():
            self.app.processEvents()
            return [(b.text(), b.isEnabled()) for b in s.tools["books"].findChildren(QPushButton)
                    if b.isVisible() and b.text().startswith("Download") and "GB" in b.text() or b.text() == "Downloading…"]
        with mock.patch("hwcheck.book_model", lambda: ("plamo-3-translate-0.8b", False)), \
                mock.patch("models.download", side_effect=RuntimeError("no network")), mock.patch.object(s, "error"):
            s._rebuild_long()
            self.assertEqual(button(), [("Download (0.6 GB)", True)])
            s._download_model(models.BY_NAME["plamo-3-translate-0.8b"])
            s._rebuild_long()
            self.assertEqual(button(), [("Downloading…", False)])
            end = time.time() + 10
            while button() != [("Download (0.6 GB)", True)] and time.time() < end:
                pass
            self.assertEqual(button(), [("Download (0.6 GB)", True)])

    def test_the_command_runs_and_says_why_a_file_failed(self):
        import os
        import sys
        import tempfile
        import time
        path = os.path.join(tempfile.mkdtemp(), "a.epub")
        open(path, "wb").close()
        p = self.panel(460)
        p.show_page("Books")
        s = p.settings()
        s.set_books([path])
        with mock.patch("gui.lenslate_cmd", lambda *a: [sys.executable, os.path.join(ROOT, "lenslate.py"), *a]):
            s.start_books()
        self.app.processEvents()
        self.assertTrue(s.book_stop.isVisible())
        end = time.time() + 30
        while s.book_proc is not None and time.time() < end:
            self.app.processEvents()
            time.sleep(.01)
        self.assertEqual(s.book_out, [("a.epub", "", "the file is damaged or is not what its name says")])


class Pasted(_Base):
    def run_with(self, code, text):
        import sys
        import time
        p = self.panel(460)
        p.show_page("Text")
        s = p.settings()
        s.text_box.setPlainText(text)
        with mock.patch("gui.lenslate_cmd", lambda *a: [sys.executable, "-c", code]):
            s.text_go.click()
        end = time.time() + 20
        while s.text_proc is not None and time.time() < end:
            self.app.processEvents()
            time.sleep(.01)
        return s

    def test_pasted_text_comes_back_and_stays_when_the_page_is_built_again(self):
        s = self.run_with("import sys; d=sys.stdin.buffer.read(); sys.stderr.write('[1/1] x'); sys.stdout.buffer.write(b'EN '+d)", "はい\n猫")
        self.assertEqual((s.text_box.toPlainText(), s.text_result.toPlainText()), ("はい\n猫", "EN はい\n猫"))
        next(b for b in s.tools["text"].findChildren(QPushButton) if b.text() == "Copy" and b.isEnabled()).click()
        self.assertEqual(self.app.clipboard().text(), "EN はい\n猫")

    def test_a_failure_says_why_and_stop_stops(self):
        s = self.run_with("import sys; sys.stderr.write('failed: the translator gave no answer\\n'); sys.exit(1)", "はい")
        self.assertEqual((s.text_in, s.text_out), ("はい", ""))
        import sys
        with mock.patch("gui.lenslate_cmd", lambda *a: [sys.executable, "-c", "import time; time.sleep(60)"]):
            s.start_text()
        proc = s.text_proc
        s.stop_text()
        self.assertIsNone(s.text_proc)
        self.assertTrue(proc.waitForFinished(5000))


# (the base's own tests run in its file)
for _name in [n for n in dir(_Base) if n.startswith("test_")]:
    for _c in (Window, Books, Pasted):
        setattr(_c, _name, None)
del _Base

if __name__ == "__main__":
    unittest.main()
