"""The daemon's command socket (`lenslate now`, and the window asking for the status every 1.5 s)."""
import types
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
from PySide6.QtCore import QCoreApplication, QEvent, QObject, QRect
from PySide6.QtGui import QGuiApplication
from PySide6.QtNetwork import QLocalServer, QLocalSocket

APP = QGuiApplication.instance() or QGuiApplication([])
import lenslate as ls  # noqa: E402


class Commands(unittest.TestCase):
    def setUp(self):
        self.d = types.SimpleNamespace(server=QLocalServer(), region=QRect(), handle=lambda cmd: "you said " + cmd)
        self.name = "lenslate-test-%d" % id(self)
        QLocalServer.removeServer(self.name)
        self.assertTrue(self.d.server.listen(self.name))
        self.d.server.newConnection.connect(lambda: ls.Daemon.on_conn(self.d))
        self.addCleanup(self.d.server.close)

    def ask(self, cmd):
        s = QLocalSocket()
        s.connectToServer(self.name)
        self.assertTrue(s.waitForConnected(1000))
        s.write(cmd.encode())
        s.flush()
        for _ in range(200):
            APP.processEvents()
            if s.bytesAvailable() or s.waitForReadyRead(10):
                break
        reply = bytes(s.readAll()).decode()
        s.disconnectFromServer()
        for _ in range(5):
            APP.processEvents()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        return reply

    def test_an_answered_connection_is_let_go(self):
        """Each one was kept for good: about 3 Windows handles a command (measured 2026-12-23, one hour)."""
        for i in range(20):
            self.assertEqual(self.ask("status %d" % i), "you said status %d" % i)
        left = [c for c in self.d.server.findChildren(QObject) if isinstance(c, QLocalSocket)]
        self.assertEqual(len(left), 0)


if __name__ == "__main__":
    unittest.main()
