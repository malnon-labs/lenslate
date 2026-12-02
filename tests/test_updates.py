"""The opt-in update check: version order, picking the newest release, once a day, never loud when offline."""
import io
import json
import os
import tempfile
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import config as cfgmod
import updates

RELEASES = [{"tag_name": "v0.3.0-rc1", "html_url": "u-rc"}, {"tag_name": "v0.2.1", "html_url": "u-021"},
            {"tag_name": "v0.9.9", "draft": True, "html_url": "u-draft"}, {"tag_name": "v0.2.0", "html_url": "u-020"}]


class Reply(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def opener_for(data):
    return lambda req, timeout=0: Reply(json.dumps(data).encode())


class UpdateTests(unittest.TestCase):
    def setUp(self):
        self.saved = updates.STATE
        updates.STATE = os.path.join(tempfile.mkdtemp(), "update-check.json")

    def tearDown(self):
        updates.STATE = self.saved

    def test_version_order(self):
        self.assertTrue(updates.is_newer("v0.10.0", "0.9.9"))
        self.assertTrue(updates.is_newer("0.2.1", "0.2.0"))
        self.assertFalse(updates.is_newer("0.2.0", "0.2.0"))
        self.assertFalse(updates.is_newer("0.3.0-rc1", "0.3.0"))   # a release candidate is before its release
        self.assertTrue(updates.is_newer("0.3.0", "0.3.0-rc1"))
        self.assertFalse(updates.is_newer("nonsense", "0.2.0"))

    def test_newest_skips_drafts_and_orders_by_version_not_position(self):
        self.assertEqual(updates.newest(RELEASES), ("v0.3.0-rc1", "u-rc"))
        self.assertEqual(updates.newest(RELEASES[1:]), ("v0.2.1", "u-021"))
        self.assertIsNone(updates.newest([]))
        self.assertIsNone(updates.newest({"message": "rate limited"}))

    def test_check_reports_newer_and_saves_the_time(self):
        import version
        major, minor, _patch = (int(x) for x in version.VERSION.split(".")[:3])
        later = "%d.%d.0" % (major, minor + 1)           # newer than whatever version this is
        r = updates.check(opener_for([{"tag_name": "v" + later, "html_url": "u-new"}] + RELEASES[1:]), now=1000.0)
        self.assertEqual((r["latest"], r["newer"], r["url"]), (later, True, "u-new"))
        self.assertEqual(updates._load()["time"], 1000.0)
        r = updates.check(opener_for([{"tag_name": "v" + version.VERSION, "html_url": "u-same"}]), now=1001.0)
        self.assertFalse(r["newer"])                     # the version in use is not "newer"

    def test_offline_is_quiet_and_not_retried_every_start(self):
        def offline(req, timeout=0):
            raise OSError("no network")
        r = updates.check(offline, now=2000.0)
        self.assertIn("error", r)
        self.assertEqual(updates._load()["time"], 2000.0)

    def test_due_needs_the_setting_and_a_day(self):
        os.environ["LENSLATE_CHECK_UPDATES"] = "true"
        try:
            cfgmod.reload() if hasattr(cfgmod, "reload") else None
            self.assertTrue(updates.due(now=10 ** 9))
            updates._save({"time": 10 ** 9 - 3600})
            self.assertFalse(updates.due(now=10 ** 9))
            self.assertTrue(updates.due(now=10 ** 9 + 90000))
        finally:
            del os.environ["LENSLATE_CHECK_UPDATES"]

    def test_off_by_default(self):
        self.assertIs(cfgmod.get("general.check_updates"), False)
        self.assertFalse(updates.due(now=10 ** 12))


if __name__ == "__main__":
    unittest.main()
