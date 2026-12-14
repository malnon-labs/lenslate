"""The local crash log and the debug info text."""
import os
import sys
import tempfile
import unittest

import debuginfo


class DebugInfoTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.saved = debuginfo.CRASH_LOG
        debuginfo.CRASH_LOG = os.path.join(self.tmp, "sub", "crash.log")

    def tearDown(self):
        debuginfo.CRASH_LOG = self.saved

    def _crash(self, msg):
        try:
            raise ValueError(msg)
        except ValueError:
            debuginfo.log_crash("test", *sys.exc_info(), name="unit test")

    def test_the_preset_reported_is_the_one_the_settings_match(self):
        # a fresh config stores "balanced" while its steps match No GPU: a bug report must say what really runs
        import config as cfgmod
        import report
        real = cfgmod.current_preset()
        stored = cfgmod.get("general.preset")
        cfgmod.set("general.preset", "fastest" if real != "fastest" else "nogpu")
        try:
            self.assertIn("general.preset = %s" % real, debuginfo.text())
            self.assertEqual(report.settings_used()["general.preset"], real)
        finally:
            cfgmod.set("general.preset", stored)

    def test_crash_is_logged_without_the_home_folder(self):
        self._crash("boom")
        log = open(debuginfo.CRASH_LOG, encoding="utf-8").read()
        self.assertIn("ValueError: boom", log)
        self.assertIn("unit test", log)
        self.assertNotIn(os.path.expanduser("~") + os.sep, log)

    def test_log_stays_small(self):
        for i in range(400):
            self._crash("x" * 2000 + str(i))
        self.assertLessEqual(os.path.getsize(debuginfo.CRASH_LOG), debuginfo.MAX_BYTES + 4)
        self.assertIn("399", open(debuginfo.CRASH_LOG, encoding="utf-8").read())   # the newest is kept

    def test_says_whether_the_native_module_is_in_use(self):
        import textflow
        saved = textflow.native
        try:
            textflow.native = None
            self.assertIn("native speed-ups (Rust): no", debuginfo.text())
            textflow.native = object()
            self.assertIn("native speed-ups (Rust): yes", debuginfo.text())
        finally:
            textflow.native = saved

    def test_text_has_the_basics_and_no_secrets(self):
        self._crash("boom")
        t = debuginfo.text()
        self.assertIn("lenslate ", t)
        self.assertIn("translator.kind", t)
        self.assertIn("ValueError: boom", t)
        self.assertNotIn("deepl_key", t)
        self.assertNotIn(os.path.expanduser("~") + os.sep, t)


if __name__ == "__main__":
    unittest.main()
