"""Read aloud: which voice tool and language, what is read, and that missing tools are said, not crashed on."""
import types
import unittest

from tests import as_linux, ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QRect
import speech

CARDS = [{"rect": QRect(10, 50, 50, 20), "orig": "ニューゲーム", "tr": "New Game", "lh": 20},
         {"rect": QRect(10, 10, 50, 20), "orig": "タイトル", "tr": "Title", "lh": 20}]


class SpeechTests(unittest.TestCase):
    def setUp(self):
        as_linux(self)

    def test_tool_choice(self):
        self.assertEqual(speech.command("hi", "pt-br", lambda n: n == "spd-say"),
                         ["spd-say", "--wait", "-l", "pt", "--", "hi"])
        self.assertEqual(speech.command("hi", "pt-br", lambda n: n == "espeak-ng"), ["espeak-ng", "-v", "pt-br", "--", "hi"])
        self.assertIsNone(speech.command("hi", "en", lambda n: None))

    def test_voice_follows_the_target_or_the_script(self):
        self.assertEqual(speech.voice_for("Portuguese (Brazil)"), "pt-br")
        self.assertEqual(speech.voice_for("anything else"), "en")
        self.assertEqual([speech.source_voice(t) for t in ("ニューゲーム", "설정", "Настройки", "设置", "Options")],
                         ["ja", "ko", "ru", "zh", "en"])

    def test_speak_reads_reading_order_in_the_right_voice(self):
        started = []
        from unittest import mock
        with mock.patch("voices.available", lambda code, base=None: False):    # no Piper voice: the system voice
            n, tool = speech.speak(CARDS, language="Spanish", which=lambda t: t == "espeak-ng" and "/x/" + t,
                                   popen=lambda cmd, **kw: started.append(cmd))
        self.assertEqual((n, tool), (2, "espeak-ng"))
        self.assertEqual(started[0][-1], "Title\nNew Game")
        self.assertIn("es", started[0])

    def test_originals_use_the_voice_of_their_language(self):
        started = []
        speech.speak(CARDS, original=True, which=lambda t: t == "espeak-ng" and "/x/" + t,
                     popen=lambda cmd, **kw: started.append(cmd))
        self.assertEqual(started[0][2], "ja")

    def test_piper_runs_in_the_background_and_the_system_voice_is_the_fallback(self):
        started, jobs = [], []
        r = speech.speak(CARDS, piper=lambda t, c: False, which=lambda t: t == "espeak-ng" and "/x/" + t,
                         popen=lambda cmd, **kw: started.append(cmd), spawn=jobs.append)
        self.assertEqual(r, (2, "piper"))
        self.assertEqual((len(jobs), started), (1, []), "nothing ran yet: it is the thread's job")
        jobs[0]()                                    # the thread: Piper failed, so espeak-ng reads
        self.assertEqual(started[0][0], "espeak-ng")

    def test_the_debug_recording_hears_what_each_voice_did(self):
        events, jobs = [], []
        speech.on_event = lambda **what: events.append(what)
        try:
            speech.speak(CARDS, piper=lambda t, c: 1 / 0, which=lambda t: t == "espeak-ng" and "/x/" + t,
                         popen=lambda cmd, **kw: None, spawn=jobs.append)
            jobs[0]()
        finally:
            speech.on_event = None
        self.assertEqual([e["step"] for e in events], ["piper", "system voice"])
        self.assertFalse(events[0]["ok"])
        self.assertIn("ZeroDivisionError", events[0]["error"])
        self.assertEqual((events[1]["tool"], events[1]["text"]), ("espeak-ng", "Title\nNew Game"))

    def test_a_crashing_voice_does_not_escape_the_thread(self):
        jobs = []
        speech.speak(CARDS, piper=lambda t, c: 1 / 0, which=lambda t: None, spawn=jobs.append)
        jobs[0]()          # no exception

    def test_the_voice_process_is_reaped_and_ended_by_stop(self):
        import subprocess
        import sys
        import time
        procs = []

        def popen(cmd, **kw):   # a stand-in voice that reads for a long time
            procs.append(subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], **kw))
            return procs[-1]
        speech.speak(CARDS, True, which=lambda t: "/usr/bin/" + t if t == "espeak-ng" else None,   # originals:
                     popen=popen)                                                               # never Piper
        self.assertIsNone(procs[0].poll())
        speech.stop(which=lambda t: None, run=lambda *a, **k: None)
        for _ in range(50):
            if procs[0].returncode is not None:
                break
            time.sleep(0.05)
        self.assertIsNotNone(procs[0].returncode)   # ended and reaped (no <defunct> left)

    def test_no_tool_is_reported_not_raised(self):
        self.assertEqual(speech.speak(CARDS, which=lambda t: None, popen=lambda *a, **k: 1 / 0), (2, None))
        self.assertEqual(speech.speak([], which=lambda t: "x"), (0, None))


class DaemonCommandTests(unittest.TestCase):
    def handle(self, cmd, cards, tool="spd-say"):
        import lenslate as ls
        d = types.SimpleNamespace(raw_cards=cards)
        orig = speech.speak
        speech.speak = lambda cards, original=False, language="English": (len(cards), tool)
        try:
            return ls.Daemon.handle(d, cmd)
        finally:
            speech.speak = orig

    def test_commands(self):
        self.assertEqual(self.handle("speak", CARDS), "reading 2 lines (spd-say)")
        self.assertTrue(self.handle("speak loudly", CARDS).startswith("usage"))
        self.assertTrue(self.handle("speak", []).startswith("error"))
        self.assertIn("no voice found", self.handle("speak", CARDS, tool=None))



class StopCommandTests(unittest.TestCase):
    def test_speak_stop_reaches_speech_stop(self):
        import types
        import lenslate as ls
        import speech
        calls = []
        orig = speech.stop
        speech.stop = lambda: calls.append(1)
        try:
            self.assertEqual(ls.Daemon.handle(types.SimpleNamespace(raw_cards=[]), "speak stop"), "stopped")
        finally:
            speech.stop = orig
        self.assertEqual(calls, [1])

    def test_peek_is_gone(self):
        import types
        import lenslate as ls
        self.assertEqual(ls.Daemon.handle(types.SimpleNamespace(raw_cards=[]), "peek"), "unknown command")


if __name__ == "__main__":
    unittest.main()
