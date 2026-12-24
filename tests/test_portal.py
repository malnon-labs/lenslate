"""Portal capture: the frame side (GStreamer) with a test picture instead of a shared screen; the portal dialog
itself needs a person and is not tested here."""
import time
import unittest

from tests import SCRATCH  # noqa: F401

import portalcap


@unittest.skipIf(portalcap.missing(), "GStreamer / PipeWire plugin not installed")
class PortalFrames(unittest.TestCase):
    def test_newest_frame_and_waiting_for_a_fresh_one(self):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)
        st = portalcap.Stream()
        st._play(Gst, "videotestsrc is-live=true ! video/x-raw,width=320,height=180,framerate=30/1")
        try:
            data, w, h, stride = st.frame(wait=5)
            self.assertEqual((w, h, stride, len(data)), (320, 180, 1280, 320 * 180 * 4))
            self.assertEqual(data[:4], b"\xff\xff\xff\xff")          # the test picture starts with a white bar
            t = time.time()
            self.assertIsNotNone(st.frame(newer_than=t, wait=3))
            self.assertGreater(st.sample_at, t)
        finally:
            st.stop()
        self.assertIsNone(st.frame(wait=0.1))

    def test_a_stream_that_ends_is_noticed(self):
        # "Stop sharing" left lenslate reading the last picture for ever
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)
        st = portalcap.Stream()
        st._play(Gst, "videotestsrc num-buffers=5 ! video/x-raw,width=320,height=180,framerate=30/1")
        try:
            end = time.time() + 5
            while not st.ended() and time.time() < end:
                time.sleep(0.05)
            self.assertTrue(st.ended())
        finally:
            st.stop()

    def test_a_running_stream_has_not_ended(self):
        import gi
        gi.require_version("Gst", "1.0")
        from gi.repository import Gst
        Gst.init(None)
        st = portalcap.Stream()
        st._play(Gst, "videotestsrc is-live=true ! video/x-raw,width=320,height=180,framerate=30/1")
        try:
            self.assertIsNotNone(st.frame(wait=5))
            self.assertFalse(st.ended())
        finally:
            st.stop()

    def test_token_is_private(self):
        import os
        portalcap._save_token("abc")
        self.assertEqual(portalcap._load_token(), "abc")
        self.assertEqual(os.stat(portalcap.TOKEN_PATH).st_mode & 0o777, 0o600)
        portalcap.forget()
        self.assertEqual(portalcap._load_token(), "")


class SharingStopped(unittest.TestCase):
    """The desktop closes the session ("Stop sharing" in the panel)."""

    def test_lenslate_drops_the_share_says_so_once_and_reads_no_old_picture(self):
        from unittest import mock
        import lenslate

        st = portalcap.Stream()
        st.sample = object()          # the last picture is still there
        st._on_closed()
        self.addCleanup(setattr, lenslate.Shared, "error", None)
        with mock.patch.object(lenslate.Shared, "stream", st), mock.patch.object(lenslate, "notify") as said:
            with self.assertRaisesRegex(RuntimeError, "sharing stopped"):
                lenslate.Shared.image()
            self.assertIsNone(lenslate.Shared.stream)
            with self.assertRaisesRegex(RuntimeError, "sharing stopped"):
                lenslate.Shared.image()
        said.assert_called_once()

    def test_another_area_drops_the_lines_of_the_one_before(self):
        from unittest import mock
        import lastarea
        import lenslate
        from PySide6.QtCore import QRect
        daemon = mock.MagicMock(raw_cards=["a"], lines_since=0.0)
        with mock.patch.object(lastarea, "add_recent"), mock.patch.object(lenslate, "trace"):
            lenslate.Daemon.on_chosen(daemon, QRect(1, 2, 30, 40), read=False, restored=True)
        self.assertEqual(daemon.raw_cards, [])            # (Copy gave the old area's lines until the next reading)
        self.assertGreater(daemon.lines_since, 0)

    def test_the_cards_go_away_with_the_share(self):
        from unittest import mock
        import lenslate

        st = portalcap.Stream()
        st._on_closed()
        self.addCleanup(setattr, lenslate.Shared, "error", None)
        self.addCleanup(setattr, lenslate.Shared, "dropped", False)
        daemon = mock.Mock(cards=["a"], raw_cards=["a"], history=["h"], gen=1)
        daemon.drop_cards = lambda: lenslate.Daemon.drop_cards(daemon)
        with mock.patch.object(lenslate.Shared, "stream", st), mock.patch.object(lenslate, "notify"):
            lenslate.Daemon.watch_share(daemon)
        self.assertEqual((daemon.cards, daemon.raw_cards, daemon.history, daemon.gen), ([], [], [], 2))
        daemon.overlay.set.assert_any_call("cards", [])
        daemon.cancel_worker.assert_called_once()
        self.assertIsInstance(daemon.lines_since, float)   # (the window forgets the line it shows too)
        daemon.cards = ["new"]
        lenslate.Daemon.watch_share(daemon)               # nothing more happened: the next cards stay
        self.assertEqual(daemon.cards, ["new"])


if __name__ == "__main__":
    unittest.main()
