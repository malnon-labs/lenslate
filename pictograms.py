"""Which icon stands beside which words (owner, 2026-12-30: "search all the places you can add an icon"). One table by the
English text, so the same words have the same icon everywhere. The words always stay; the shapes are in iconpaths.py."""
from i18n import _
from PySide6.QtWidgets import QMenu, QPushButton, QWidget

import theme

ICONS = {
    # tabs, pages and groups of settings
    "Comics inside a web page": "globe", "A folder of pages…": "folder", "Images": "pictures", "Games": "games", "Comics": "comic", "Books": "book", "Text": "text", "Text to translate": "text", "Downloads": "downloads", "Translation": "translate",
    "Boxes": "talk", "Playing": "play", "Window": "window", "System": "chip", "Advanced": "adjust", "Languages": "globe",
    "Reading and translating": "glasses", "Boxes in the game": "talk", "Timing": "clock", "Keys while playing": "keys",
    "Game plugins": "games", "How lenslate sees the screen": "screen", "In your browser": "globe", "Updates": "now",
    "Troubleshooting": "help", "Files": "folder", "Keyboard shortcuts": "keys", "How this window looks": "drop", "On the screen": "screen", "Inside a web page": "globe",
    "A downloaded comic": "comic", "Vertical Japanese": "text", "Translator": "translate", "Add a game": "plus",
    # the menu
    "Report a problem…": "report", "&Help": "help", "Close window": "close", "Close": "close", "Hide window (keep running)": "hide", "Quit": "power",
    "Run setup again…": "repeat", "Measure this PC's speed…": "quick", "Check for updates": "now", "Copy debug info": "copy",
    "Open reports folder": "folder", "About lenslate": "info", "Choose area…": "area", "Choose what to share…": "screen",
    "Hide this box": "hide", "Report this line": "report", "Original": "undo",
    "Copy all lines": "copy", "Read all lines aloud": "sound", "Translations": "translate", "Originals": "text",
    "For study": "book", "Read translations": "translate", "Read originals": "text", "Stop reading": "stop",
    # buttons
    "Undo": "undo", "Save": "check", "Correct…": "edit", "Delete selected": "trash", "Remove": "trash", "Choose…": "folder",
    "Choose a folder…": "folder", "Choose a file…": "text", "Choose files…": "text", "Open folder": "folder", "Open": "open", "Done": "check",
    "Open result folder": "folder", "Load offline pack…": "folder", "Preview 3 pictures": "eye", "Translate folder": "translate",
    "Translate": "translate", "Stop": "stop", "Set up": "plus", "Set it up…": "plus", "Add row": "plus", "Use all suggestions": "check",
    "Install game plugin": "downloads", "Remove game plugin": "trash", "Translate all its text now": "translate",
    "Remove from the list": "close", "Find character names": "search", "Choose its window": "window",
    "Choose its program (.exe)": "chip", "Choose its folder": "folder", "Save to my games": "check", "Download": "downloads",
    "Restart": "now", "Got it": "check", "Choose another area…": "area", "Measure this PC": "quick", "Compare all…": "scales",
    "Downloads…": "downloads", "Change keys…": "keys", "Other colour…": "drop", "Back to the default look": "undo",
    "Add to app menu": "plus", "Remove from app menu": "close", "Open config.toml": "edit", "Try again": "now",
    "Detailed setup…": "adjust", "Copy": "copy", "No key": "close",
}
# the choices of a setting (parts.Segments): {value: icon}
CHOICES = {
    "overlay.style": {"cover": "talk", "erase": "translate", "above": "glasses"},
    "overlay.colors": {"game": "games", "dark": "moon", "light": "sun", "contrast": "eye"},
    "overlay.show": {"all": "copy", "pointer": "pointer"},
    "appearance.theme": {"system": "screen", "light": "sun", "dark": "moon"},
    "ocr.gpu": {"off": "chip", "all": "card", "reader": "card"},
    "translator.device": {"auto": "spark", "cpu": "chip", "gpu": "card"},
}
ON = {"primary": "on_primary", "download": "on_primary", "danger": "danger_text", "stop": "danger_text_on_tint",
      "quiet": "accent", "advanced": "advanced_text"}


def of(text):
    """The icon for these (translated) words, or None."""
    if of.language != _("Languages"):                       # (made once per language)
        of.language, of.table = _("Languages"), {}
        for k, v in ICONS.items():
            of.table.setdefault(_(k), v)
    return of.table.get(text)


of.language, of.table = None, {}


def dress(root):
    """The icons for every button and menu entry under a widget that has none of its own. Again after a theme change
    for the menus (repaint_icons does the buttons)."""
    from playpage import with_icon
    for b in root.findChildren(QPushButton):
        name = of(b.text()) if b.icon().isNull() and b.property("role") != "segment" else None
        if name:
            role = b.property("role")
            with_icon(b, name, ON.get(role, "text"), on="accent" if role == "tab" else None)
    for m in root.findChildren(QMenu):
        dress_menu(m)


def dress_menu(m):
    from parts import icon
    t = theme.tokens()
    for a in m.actions():
        name = of(a.text()) if not a.isCheckable() else None        # (an icon takes the place of the tick)
        if name:
            a.setIcon(icon(name, t["text"], t["text_disabled"]))


def heading(label, title):
    """A group's title with its icon before it; the label itself where there is none."""
    from playpage import with_icon
    from PySide6.QtCore import Qt
    from PySide6.QtWidgets import QHBoxLayout, QLabel
    name = of(title)
    if not name:
        return label
    w = QWidget()
    row = QHBoxLayout(w)
    row.setContentsMargins(0, 0, 0, 0)
    row.setSpacing(8)
    row.addWidget(with_icon(QLabel(), name, "accent"), 0, Qt.AlignTop)
    row.addWidget(label, 1)
    return w
