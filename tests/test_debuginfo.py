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
