"""The setup's "Test" for a hotkey: while it waits, a pressed hotkey is only shown there and does not do its work.

A hotkey reaches lenslate as a program the desktop starts (`lenslate select`), or on Windows through whichever lenslate
process holds the keys. Each of these asks taken() first; outside a test nobody listens and the key goes on as always.
"""
import os

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

import config as cfgmod
import plat

ACTIONS = ("main", "now", "select", "auto", "toggle")
_here = []       # the Listener of this process, while it waits


def _name():
    return plat.socket_name(cfgmod.runtime_dir()) + "-keytest"


def taken(cmd):
    """True when a setup window waits for a hotkey and was given this one."""
    if cmd not in ACTIONS:
        return False
    if _here:
        _here[0].pressed.emit(cmd)
        return True
    s = QLocalSocket()
    s.connectToServer(_name())
    if not s.waitForConnected(200):      # (nobody listens: known at once)
        return False
    s.write(cmd.encode())
    s.flush()
    s.waitForBytesWritten(1000)
    s.disconnectFromServer()
    return True


class Listener(QObject):
    pressed = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.server = None

    def start(self):
        if self.server is not None:
            return
        self.server = QLocalServer(self)
        self.server.setSocketOptions(QLocalServer.UserAccessOption)
        QLocalServer.removeServer(_name())
        self.server.newConnection.connect(self._got)
        self.server.listen(_name())
        _here[:] = [self]

    def stop(self):
        if self in _here:
            _here.remove(self)
        if self.server is not None:
            self.server.close()
            self.server.deleteLater()
            self.server = None

    def _got(self):
        while self.server is not None and self.server.hasPendingConnections():
            s = self.server.nextPendingConnection()
            if not s.bytesAvailable():
                s.waitForReadyRead(500)
            cmd = os.fsdecode(bytes(s.readAll())).strip()
            s.deleteLater()
            if cmd in ACTIONS:
                self.pressed.emit(cmd)
