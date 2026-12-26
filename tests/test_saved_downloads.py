"""The Saved and Downloads pages (docs/SPEC.md chunk 7, design B 4.8 and 4.9). Saved: a search, Show (All / My corrections
/ Machine), the user's own lines marked, and an Undo after a deletion that brings back the text and its mark. Downloads:
one page of groups with a filter, what the settings still need, and one button for all of that. Nothing is downloaded
for real here."""
import os
import tempfile
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtWidgets import QApplication

import config as cfgmod
import textflow as tf


class Pages(unittest.TestCase):
    def setUp(self):
        import gui
        import theme
        self.app = QApplication.instance() or QApplication(["t"])
        theme.install(self.app)
        self.gui = gui

    def window(self, page):
        win = self.gui.MainWindow()
        self.addCleanup(win.deleteLater)
        self.addCleanup(win.close_tools)
        win.show_page(page)
        self.app.processEvents()
        return win


class Unmark(unittest.TestCase):
    def test_a_line_is_the_machines_again(self):
        path = os.path.join(tempfile.mkdtemp(), "translations.json")
        c, other = tf.TextCache(path), tf.TextCache(path)
        for k in ("a", "b"):
            c.put(k, k.upper())
            c.mark_fixed(k)
        c.save()
        other.mark_fixed("c")                  # (another lenslate process)
        c.unmark_fixed(["a"])
        self.assertFalse(c.is_fixed("a"))
        self.assertEqual(tf.TextCache(path).fixed, {"b", "c"})
        c.mark_fixed("a")
        self.assertEqual(tf.TextCache(path).fixed, {"a", "b", "c"})


class Saved(Pages):
    def setUp(self):
        super().setUp()
        self.addCleanup(cfgmod.set, "paths.cache", cfgmod.get("paths.cache"))
        self.tmp = tempfile.mkdtemp()
        cfgmod.set("paths.cache", os.path.join(self.tmp, "translations.json"))
        self.path = tf.cache_file(cfgmod.cache_path(), cfgmod.get("translator.kind"), cfgmod.get("translator.llm_model"))
        c = tf.TextCache(self.path)
        for k, v in (("宿屋", "Inn"), ("所持金", "Money"), ("お前は誰だ", "Who the hell are you?")):
            c.put(k, v)
        c.save()
        c.mark_fixed("お前は誰だ")

    def rows(self, win):
        t = win.fix_table
        return {t.item(r, 0).text(): t.item(r, 1).text() for r in range(t.rowCount())}

    def row(self, win, orig):
        return next(r for r in range(win.fix_table.rowCount()) if win.fix_table.item(r, 0).text() == orig)

    def show(self, win, what):
        win.fix_show[what].click()

    def disk(self):
        return tf.TextCache(self.path)

    def test_show_all_mine_or_the_machines(self):
        win = self.window("saved")
        self.assertEqual([b.text().removeprefix("✓ ") for b in win.fix_show.values()],
                         ["All", "My corrections", "Machine"])
        self.assertEqual(len(self.rows(win)), 3)
        self.show(win, "mine")
        self.assertEqual(self.rows(win), {"お前は誰だ": "Who the hell are you?"})
        self.show(win, "machine")
        self.assertEqual(set(self.rows(win)), {"宿屋", "所持金"})
        win.fix_search.setText("inn")
        win.load_fixes()
        self.assertEqual(set(self.rows(win)), {"宿屋"})

    def test_my_lines_are_marked(self):
        win = self.window("saved")
        self.assertIn("yours", win.fix_table.item(self.row(win, "お前は誰だ"), 2).text())
        self.assertEqual(win.fix_table.item(self.row(win, "宿屋"), 2).text(), "")

    def test_unsaved_edits_survive_the_filter_and_are_kept_when_saved(self):
        win = self.window("saved")
        self.assertFalse(win.fix_save.isEnabled())
        win.fix_table.item(self.row(win, "宿屋"), 1).setText("Tavern")
        self.assertTrue(win.fix_save.isEnabled())
        self.show(win, "mine")
        self.show(win, "all")
        win.rebuild_pages()
        self.assertEqual(self.rows(win)["宿屋"], "Tavern")
        self.assertEqual(self.disk().data["宿屋"], "Inn")
        win.fix_save.click()
        self.assertEqual(self.disk().data["宿屋"], "Tavern")
        self.assertIn("宿屋", self.disk().fixed)
        self.assertIn("yours", win.fix_table.item(self.row(win, "宿屋"), 2).text())
        self.assertFalse(win.fix_save.isEnabled())

    def test_a_save_that_fails_keeps_what_was_typed(self):
        win = self.window("saved")
        win.fix_table.item(self.row(win, "宿屋"), 1).setText("Tavern")
        with mock.patch.object(tf.TextCache, "save", side_effect=OSError("disk full")):
            win.save_fixes()
        win.load_fixes()
        self.assertEqual(self.rows(win)["宿屋"], "Tavern")
        self.assertTrue(win.fix_save.isEnabled())

    def test_undo_brings_back_the_text_and_the_mark(self):
        win = self.window("saved")
        win.fix_table.selectAll()
        win.delete_fixes()
        self.assertEqual(self.rows(win), {})
        self.assertEqual((self.disk().data, self.disk().fixed), ({}, set()))
        strip = win.tools["saved"].messages
        self.assertFalse(strip.button.isHidden())
        self.assertEqual(strip.button.text(), "Undo")
        strip.button.click()
        self.assertEqual(self.disk().data, {"宿屋": "Inn", "所持金": "Money", "お前は誰だ": "Who the hell are you?"})
        self.assertEqual(self.disk().fixed, {"お前は誰だ"})
        self.assertEqual(len(self.rows(win)), 3)

    def test_undo_does_not_replace_a_newer_correction(self):
        win = self.window("saved")
        win.fix_table.selectRow(self.row(win, "宿屋"))
        win.delete_fixes()
        other = self.disk()                     # (the Play page's Correct, meanwhile)
        other.put("宿屋", "Guesthouse")
        other.save()
        other.mark_fixed("宿屋")
        win.tools["saved"].messages.button.click()
        self.assertEqual(self.disk().data["宿屋"], "Guesthouse")

    def test_undo_brings_back_an_unsaved_edit_too(self):
        win = self.window("saved")
        r = self.row(win, "宿屋")
        win.fix_table.item(r, 1).setText("Tavern")
        win.fix_table.selectRow(r)
        win.delete_fixes()
        win.tools["saved"].messages.button.click()
        self.assertEqual(self.rows(win)["宿屋"], "Tavern")
        self.assertEqual(self.disk().data["宿屋"], "Inn")

    def test_the_next_message_has_no_undo(self):
        win = self.window("saved")
        win.fix_table.selectRow(0)
        win.delete_fixes()
        win.say("something else")
        self.assertTrue(win.tools["saved"].messages.button.isHidden())

    def test_correct_opens_the_same_small_dialog(self):
        win = self.window("saved")
        win.fix_table.selectRow(self.row(win, "宿屋"))
        d = win.correct_fix()
        self.assertEqual((d.original.text(), d.machine.text()), ("宿屋", "Inn"))
        d.yours.setText("Tavern")
        d.accept()
        self.assertEqual(self.disk().data["宿屋"], "Tavern")
        self.assertIn("宿屋", self.disk().fixed)
        self.assertEqual(self.rows(win)["宿屋"], "Tavern")

    def test_a_line_corrected_elsewhere_shows_when_the_page_opens_again(self):
        win = self.window("saved")
        c = self.disk()
        c.put("新しい", "New")
        c.save()
        win.open_tool("saved")
        self.assertIn("新しい", self.rows(win))


class SavedReview(Saved):
    """Found in the review of 2026-12-23."""

    def select(self, win, orig):
        win.fix_table.selectRow(self.row(win, orig))

    def test_typing_the_stored_wording_back_drops_the_unsaved_edit(self):
        win = self.window("saved")
        win.fix_table.item(self.row(win, "宿屋"), 1).setText("Hotel")
        self.select(win, "宿屋")
        d = win.correct_fix()
        self.assertEqual(d.yours.text(), "Hotel")
        d.yours.setText("Inn")
        d.accept()
        self.assertEqual(self.rows(win)["宿屋"], "Inn")
        self.assertFalse(win.fix_save.isEnabled())
        self.assertFalse(self.disk().is_fixed("宿屋"))

    def test_the_unsaved_edit_itself_can_be_saved_there(self):
        win = self.window("saved")
        win.fix_table.item(self.row(win, "宿屋"), 1).setText("Hotel")
        self.select(win, "宿屋")
        win.correct_fix().accept()
        self.assertEqual(self.disk().get("宿屋"), "Hotel")

    def test_the_names_used_for_a_line_are_not_shown_as_its_text(self):
        import names as nm
        c = tf.TextCache(self.path)
        c.put("勇気だ 行くぞ\x1f" + nm.NameBook.key_suffix([("勇気", "Yuuki"), ("魔王", "Demon King")]), "It's Yuuki, let's go")
        c.put("a = b", "x")
        c.save()
        rows = self.rows(self.window("saved"))
        self.assertIn("勇気だ 行くぞ", rows)
        self.assertIn("a = b", rows)

    def test_a_cell_being_typed_in_survives_a_rebuild(self):
        from PySide6.QtCore import QEvent
        from PySide6.QtWidgets import QLineEdit
        win = self.window("saved")
        win.fix_table.editItem(win.fix_table.item(self.row(win, "宿屋"), 1))
        self.app.processEvents()
        ed = win.fix_table.findChild(QLineEdit)
        ed.setText("Tav")
        self.assertTrue(win.fix_table.isVisible())
        win.rebuild_pages()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)       # (an editor taken away goes now)
        self.assertEqual([e.text() for e in win.fix_table.findChildren(QLineEdit)], ["Tav"])


class Downloads(Pages):
    MISSING = [("quickmt Japanese → English", 0.41)]

    def window(self, missing=(), installed=()):
        import hwcheck
        import models
        for name in installed:
            p = models.BY_NAME[name].path
            os.makedirs(p, exist_ok=True)
            open(os.path.join(p, ".complete"), "w").close()
            self.addCleanup(__import__("shutil").rmtree, p, True)
        self.missing = list(missing)
        patch = mock.patch.object(hwcheck, "missing_downloads", lambda *a, **k: list(self.missing))
        patch.start()
        self.addCleanup(patch.stop)
        self.started = []
        patch = mock.patch.object(models, "download", lambda name, progress=None: self.started.append(name))
        patch.start()
        self.addCleanup(patch.stop)
        return super().window("downloads")

    @staticmethod
    def shown(win):
        return {k for k, r in win.download_rows.items() if not r.isHidden()}

    def pump(self, until):
        import time
        end = time.time() + 5
        while not until() and time.time() < end:
            self.app.processEvents()
            time.sleep(0.01)
        self.assertTrue(until())

    def test_everything_is_on_one_page(self):
        import models
        import voices
        win = self.window()
        keys = self.shown(win)
        pairs = {"model:quickmt-%s-%s" % p for p in models.MORE_PAIRS}       # (the experimental ones: behind a button)
        self.assertLessEqual({"model:" + m.name for m in models.CATALOG} - pairs, keys)
        self.assertFalse(pairs & keys)
        win.more_btn.click()
        self.assertLessEqual({"model:" + m.name for m in models.CATALOG}, self.shown(win))
        self.assertLessEqual({"voice:" + c for c in voices.VOICES} | {"dict:zh", "dict:ja"}, keys)
        self.assertIn(cfgmod.models_dir(), win.download_place.text().replace("\u200b", ""))
        self.assertEqual([b.text().removeprefix("✓ ") for b in win.download_show.values()],
                         ["All", "Installed", "Needed by your settings"])

    def test_the_filter(self):
        win = self.window(self.MISSING, installed=["quickmt-zh-en"])
        win.download_show["installed"].click()
        self.assertEqual(self.shown(win), {"model:quickmt-zh-en"})
        self.assertEqual([s.isHidden() for s, _keys in win.download_groups].count(False), 1)    # no empty groups
        win.download_show["needed"].click()
        self.assertEqual(self.shown(win), {"model:quickmt-ja-en"})
        self.assertTrue(win.download_none.isHidden())
        win.rebuild_pages()                     # (a voice was installed, a setting changed): the same filter stays
        self.app.processEvents()
        self.assertEqual(self.shown(win), {"model:quickmt-ja-en"})

    def test_nothing_needed_says_so(self):
        win = self.window()
        self.assertTrue(win.download_all.isHidden())
        win.download_show["needed"].click()
        self.assertFalse(win.download_none.isHidden())

    def test_download_all_needed_only_after_a_click_and_only_those(self):
        win = self.window(self.MISSING)
        self.assertEqual(self.started, [])
        self.assertIn("0.4", win.download_all.text())
        win.download_all.click()
        self.pump(lambda: self.started and not win.tasks)
        self.assertEqual(self.started, ["quickmt-ja-en"])

    def test_not_enough_disk_space_starts_nothing(self):
        import hwcheck
        win = self.window(self.MISSING)
        with mock.patch.object(hwcheck, "disk_free_gb", return_value=0.1):
            win.download_all.click()
        self.assertEqual((self.started, win.tasks), ([], {}))
        self.assertEqual(win.tools["downloads"].messages.kind, "error")

    def test_a_running_download_shows_after_the_page_is_built_again(self):
        win = self.window(self.MISSING)
        win.tasks["model:quickmt-ja-en"] = {"value": 500, "text": "half"}
        self.addCleanup(win.tasks.clear)
        win.rebuild_pages()
        self.app.processEvents()
        btn, bar = win.model_rows["quickmt-ja-en"]
        self.assertFalse(btn.isEnabled())
        self.assertFalse(bar.isHidden())
        self.assertFalse(win.download_all.isEnabled())       # (everything needed is on its way)


class Narrow(Pages):
    def test_both_fit_a_340_px_window(self):
        from PySide6.QtWidgets import QScrollArea
        win = self.window("saved")
        for key in ("saved", "downloads"):
            t = win.open_tool(key)
            t.resize(340, 600)
            for _ in range(4):
                self.app.processEvents()
            area = t.body.findChild(QScrollArea)
            self.assertLessEqual(area.widget().minimumSizeHint().width(), area.viewport().width(), key)

    def test_a_long_windows_folder_can_wrap(self):
        """Text breaks after / by itself, but not after \\."""
        import config as cfgmod
        long = "C:\\Users\\Somebody\\AppData\\Local\\lenslate-with-a-long-name\\cache\\models"
        with mock.patch.object(cfgmod, "models_dir", lambda *a: long):
            win = self.window("downloads")
            t = win.open_tool("downloads")
            t.resize(340, 600)
            self.app.processEvents()
        self.assertLessEqual(win.download_place.minimumSizeHint().width(), 200)


if __name__ == "__main__":
    unittest.main()
