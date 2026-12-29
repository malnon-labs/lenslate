"""Review findings on fc7a688 (2026-12-17), one test each where a test can hold them."""
import unittest
from unittest import mock

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QPoint, QRect

import config as cfgmod
import hwcheck

KEYS = ("translator.kind", "translator.llm_model", "ocr.reading", "translator.sources", "translator.language",
        "translator.device", "ocr.gpu", "general.preset")

import settingspages  # noqa: E402
settingspages.SettingsPages.fine = True      # (these look at what is under Fine-tune)


class Keep(unittest.TestCase):
    def setUp(self):
        was = {k: cfgmod.get(k) for k in KEYS}
        self.addCleanup(cfgmod.set_many, was)


class OldNoGpuConfigs(Keep):
    def test_an_old_no_gpu_config_stays_on_the_processor(self):
        data = cfgmod._read()
        self.addCleanup(cfgmod.write, data)
        old = {k: dict(v) for k, v in data.items() if isinstance(v, dict)}
        old.setdefault("general", {})["preset"] = "nogpu"
        old.setdefault("translator", {})["kind"] = "mt"
        old["translator"].pop("device", None)
        cfgmod.write(old)
        cfgmod.migrate()
        self.assertEqual(cfgmod.get("translator.device"), "cpu")
        self.assertEqual(cfgmod.current_preset(), "nogpu")


class ChecksJudgeWhatWillRun(Keep):
    PC = {"cpu": "x", "threads": 8, "ram_gb": 16, "ram_free_gb": 10, "disk_free_gb": 100,
          "gpus": [{"vendor": "NVIDIA", "name": "GTX 1050", "vram_mb": 2048, "used_mb": 300, "dedicated": True}]}

    def test_processor_only_on_a_language_model_keeps_the_model(self):
        cfgmod.set_many({"translator.sources": "ko", "translator.language": "English", "translator.kind": "llm",
                         "translator.llm_model": "gemma-4-e2b", "ocr.reading": "fast"})
        v = hwcheck.with_choice(cfgmod.PRESETS["nogpu"]["values"])
        self.assertEqual((v["translator.kind"], v["translator.device"]), ("llm", "cpu"))
        need = hwcheck.preset_needs(v, info=self.PC)
        self.assertEqual(need["vram_gb"], 0)                 # on the processor: normal memory, not the card's
        texts = hwcheck.check(v, self.PC, downloads=False)
        self.assertFalse([t for t in texts if "literal" in t])

    def test_detailed_on_a_small_card_is_warned_about(self):
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English", "translator.device": "gpu"})
        v = hwcheck.with_choice(cfgmod.level_values("detailed"))
        texts = hwcheck.check(v, self.PC, downloads=False)
        self.assertTrue(texts)


class CustomGraphicsCardUse(Keep):
    def test_custom_brings_back_only_where_it_runs(self):
        import gui
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication(["t"])
        cfgmod.set_many({"translator.sources": "ja", "translator.language": "English"})
        cfgmod.apply_level("balanced")
        cfgmod.set_many({"ocr.gpu": "off", "translator.device": "gpu"})       # matches no preset: custom
        w = gui.MainWindow()
        self.addCleanup(w.deleteLater)
        w.show_page("translation")
        self.assertEqual(cfgmod.current_preset(), "custom")
        w.pick_preset("balanced", check=False)
        cfgmod.apply_level("detailed")
        w.restore_custom()
        self.assertEqual((cfgmod.get("translator.device"), cfgmod.get("ocr.gpu")), ("gpu", "off"))
        self.assertEqual(cfgmod.current_level(), "detailed")


class RecentOnAMissingMonitor(unittest.TestCase):
    def test_areas_on_a_monitor_that_is_gone_are_not_offered(self):
        import lastarea
        from PySide6.QtGui import QGuiApplication
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication(["t"])
        import companion
        from tests.test_companion import FakeOverlay
        self.addCleanup(lastarea.forget_recent)
        lastarea.forget_recent()
        here = QGuiApplication.primaryScreen().name()
        lastarea.add_recent("GONE-9", [0, 0, 100, 100])
        lastarea.add_recent(here, [0, 0, 200, 100])
        p = companion.Panel(send=FakeOverlay().send, run=lambda *a: None)
        p.timer.stop()
        self.addCleanup(p.deleteLater)
        self.assertEqual([e["screen"] for e in p._recent()], [here])


class BarFollowsWhatIsDrawn(unittest.TestCase):
    """Daemon._bar_pointer on a stand-in daemon."""

    CARD = {"x": 100, "y": 300, "w": 400, "h": 60, "ox": 100, "oy": 300, "ow": 400, "oh": 60, "orig": "a",
            "text": "A"}

    def daemon(self, cover=(), parked=False):
        import types
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.instance() or QGuiApplication([])
        import cardbar
        import lenslate as ls
        d = types.SimpleNamespace(cards=[self.CARD], cover=list(cover), _parked=parked, selecting=False,
                                  screen=QGuiApplication.primaryScreen(), bar_card=None, bar=None,
                                  bar_follow=cardbar.Follow(), _bar_misses=0, _bar_blind=False, shown=[],
                                  BAR_BLIND_AFTER=ls.Daemon.BAR_BLIND_AFTER)
        d.bar_hide = lambda: None
        d.bar_sync = lambda: None
        d._bar_show = lambda card: d.shown.append(card)
        d.go = lambda p: ls.Daemon._bar_pointer(d, p)
        return d

    def p(self, d, x, y):
        return d.screen.geometry().topLeft() + QPoint(x, y)

    def test_a_card_under_another_window_gets_no_bar(self):
        d = self.daemon(cover=[QRect(0, 0, 1000, 1000)])
        d.go(self.p(d, 150, 320)); d.go(self.p(d, 150, 320))
        self.assertEqual(d.shown, [])

    def test_parked_cards_get_no_bar(self):
        d = self.daemon(parked=True)
        d.go(self.p(d, 150, 320)); d.go(self.p(d, 150, 320))
        self.assertEqual(d.shown, [])

    def test_a_drawn_card_gets_it(self):
        d = self.daemon()
        d.go(self.p(d, 150, 320)); d.go(self.p(d, 150, 320))
        self.assertEqual(d.shown, [self.CARD])

    def test_one_failed_pointer_answer_does_not_turn_it_off(self):
        import lenslate as ls
        d = self.daemon()
        d.go(None)
        self.assertFalse(d._bar_blind)
        for _ in range(ls.Daemon.BAR_BLIND_AFTER):
            d.go(None)
        self.assertTrue(d._bar_blind)


class X11FocusAfterAFix(unittest.TestCase):
    def test_the_game_gets_the_keyboard_back(self):
        import types
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.instance() or QGuiApplication([])
        import cardbar
        import lenslate as ls
        props = {"editing": True}
        calls = []
        active = [4242]
        root = types.SimpleNamespace(property=lambda k: props[k], winId=lambda: 77,
                                     requestActivate=lambda: (calls.append("activate"), active.__setitem__(0, 77)))
        d = types.SimpleNamespace(bar=types.SimpleNamespace(root=root), bar_follow=cardbar.Follow(),
                                  _bar_fit=lambda: None, bar_keys=False,
                                  _bar_keyboard=lambda on: ls.Daemon._bar_keyboard(d, on))
        fake = types.SimpleNamespace(active_window=lambda: active[0], focus_window=lambda w: calls.append(("focus", w)))
        with mock.patch.object(ls, "X11", True), mock.patch.object(ls, "xb", fake, create=True):
            ls.Daemon._bar_editing(d)
            props["editing"] = False
            ls.Daemon._bar_editing(d)
        self.assertEqual(calls, ["activate", ("focus", 4242)])
        self.assertFalse(d.bar_follow.editing)

    def test_another_window_that_took_the_keyboard_keeps_it(self):
        """Alt-tab while typing a fix: the bar hides, and the keyboard must not jump back to the hidden game."""
        import types
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.instance() or QGuiApplication([])
        import cardbar
        import lenslate as ls
        props = {"editing": True}
        calls = []
        active = [4242]
        root = types.SimpleNamespace(property=lambda k: props[k], winId=lambda: 77,
                                     requestActivate=lambda: (calls.append("activate"), active.__setitem__(0, 77)))
        d = types.SimpleNamespace(bar=types.SimpleNamespace(root=root), bar_follow=cardbar.Follow(),
                                  _bar_fit=lambda: None, bar_keys=False,
                                  _bar_keyboard=lambda on: ls.Daemon._bar_keyboard(d, on))
        fake = types.SimpleNamespace(active_window=lambda: active[0], focus_window=lambda w: calls.append(("focus", w)))
        with mock.patch.object(ls, "X11", True), mock.patch.object(ls, "xb", fake, create=True):
            ls.Daemon._bar_editing(d)
            active[0] = 9999                      # a browser took the keyboard
            props["editing"] = False
            ls.Daemon._bar_editing(d)
        self.assertEqual(calls, ["activate"])


class TestbenchPresets(unittest.TestCase):
    def test_every_preset_becomes_environment_settings(self):
        import os
        import testbench
        keep = {k: os.environ.get(k) for k in ("LENSLATE_READING", "LENSLATE_OCR_GPU", "LENSLATE_TRANSLATOR",
                                                "LENSLATE_SETTLE", "LENSLATE_MODEL", "LENSLATE_DEVICE")}

        def back():
            for k, v in keep.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)
        self.addCleanup(back)
        for name in cfgmod.PRESET_ORDER:
            testbench._apply_env(name)
            self.assertEqual(os.environ["LENSLATE_READING"], "fast")
            self.assertEqual(os.environ["LENSLATE_DEVICE"], cfgmod.PRESETS[name]["values"]["translator.device"])
        self.assertEqual(os.environ["LENSLATE_TRANSLATOR"], "llm")


class DecliningADownload(Keep):
    def test_no_falls_back_to_quick_without_a_second_question(self):
        import gui
        import models
        from PySide6.QtWidgets import QApplication, QMessageBox
        QApplication.instance() or QApplication(["t"])
        cfgmod.set_many({"translator.kind": "llm", "translator.llm_model": "gemma-4-e2b", "translator.sources": "ko",
                         "translator.language": "English"})
        w = gui.MainWindow()
        self.addCleanup(w.deleteLater)
        w.level_fits = lambda name: self.fail("asked again about %s" % name)
        with mock.patch.object(models.Model, "installed", return_value=False), \
                mock.patch.object(QMessageBox, "question", return_value=QMessageBox.No):
            w.offer_model()
        self.assertEqual(cfgmod.current_level(), "quick")
