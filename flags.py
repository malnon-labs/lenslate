"""A country's flag beside each language, for finding it at a glance (owner, 2026-12-30). The name always stands beside it: a
language is not a country. The pictures are i18n/flags/<language code>.png, from flag-icons (MIT)."""
import os

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QPixmap

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "i18n", "flags")
SIZE = QSize(20, 15)
_made = {}


def icon(code):
    """The flag for a language code; an empty icon for one without."""
    if code not in _made:
        path = os.path.join(HERE, "%s.png" % code)
        pic = QPixmap(path) if os.path.exists(path) else QPixmap()
        if not pic.isNull():
            pic.setDevicePixelRatio(2)
        _made[code] = QIcon(pic) if not pic.isNull() else QIcon()
    return _made[code]


def mark(box, code_of):
    """The flags on a list's entries. code_of(the entry's value): its language code, or None."""
    box.setIconSize(SIZE)
    for i in range(box.count()):
        code = code_of(box.itemData(i)) if box.itemData(i) else None
        if code:
            box.setItemIcon(i, icon(code))
