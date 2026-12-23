"""The command socket lives in the user's own runtime folder, and the window and the overlay agree on it."""
import os
import unittest

import tests  # noqa: F401  (scratch config)
from tests import linux_only


class CommandSocket(unittest.TestCase):
    @linux_only("a socket file; Windows has named pipes")
    def test_socket_is_a_private_path_shared_by_window_and_overlay(self):
        import gui
        import lenslate
        self.assertTrue(os.path.isabs(lenslate.SOCK), lenslate.SOCK)   # a bare name would go to the shared /tmp
        self.assertEqual(gui.SOCK, lenslate.SOCK)
        runtime = os.environ.get("XDG_RUNTIME_DIR")
        if runtime:
            self.assertEqual(os.path.dirname(lenslate.SOCK), runtime)


if __name__ == "__main__":
    unittest.main()
