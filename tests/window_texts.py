"""Every text lenslate's windows show, collected from the real widgets (run in its own process per language).

    python3 -m tests.window_texts LANG      prints a JSON list of {"text", "where"}

Opens the settings window (every page, tab and dropdown), the tray menu, the setup window (every page) and the
Keyboard shortcuts dialog offscreen, with the private test folders from tests/__init__.py. Used by
tests/test_i18n_windows.py: a text shown the same in English and in another language was not translated.
"""
import json
import re
import sys

from tests import SCRATCH  # noqa: F401 - private config, cache and data folders; Qt offscreen


def collect(lang):
    import i18n
    i18n.set_language(lang)
    from PySide6.QtWidgets import (QAbstractButton, QApplication, QComboBox, QGroupBox, QLabel, QLineEdit,
                                   QListWidget, QMenu, QSystemTrayIcon, QTableWidget, QTabWidget, QWidget,
                                   QWizard, QWizardPage)
    app = QApplication.instance() or QApplication(["lenslate-test"])
    i18n.install_qt(app)
    import theme
    theme.install(app)
    found = {}

    def add(text, where):
        if isinstance(text, str):
            text = re.sub(r"<[^>]+>", " ", text).replace("&&", "&").replace("&nbsp;", " ")
            text = re.sub(r"\s+", " ", text).strip()
            if text:
                found.setdefault(text, where)

    def menu(m, where):
        for a in m.actions():
            add(a.text(), where)       # (a menu entry's tooltip is its text unless set: not counted)
            if a.menu():
                menu(a.menu(), where)

    def walk(root, where):
        for w in [root] + root.findChildren(QWidget):
            add(w.toolTip(), where)
            add(w.property("help"), where)
            if isinstance(w, QLabel) and not w.property("proper_names"):     # (the processor's name)
                add(w.text(), where)
            if isinstance(w, QAbstractButton):
                add(w.text(), where)
            if isinstance(w, QComboBox):   # a list of proper names (fonts): only its own first entry is text
                for i in range(1 if w.property("proper_names") else w.count()):
                    add(w.itemText(i), where)
            if isinstance(w, QGroupBox):
                add(w.title(), where)
            if isinstance(w, QLineEdit):
                add(w.placeholderText(), where)
            if isinstance(w, QTabWidget):
                for i in range(w.count()):
                    add(w.tabText(i), where)
                    add(w.tabToolTip(i), where)
            if isinstance(w, QListWidget):
                for i in range(w.count()):
                    add(w.item(i).text(), where)
                    add(w.item(i).toolTip(), where)
            if isinstance(w, QTableWidget):
                for c in range(w.columnCount()):
                    h = w.horizontalHeaderItem(c)
                    if h:
                        add(h.text(), where)
                        add(h.toolTip(), where)
            if isinstance(w, QWizardPage):
                add(w.title(), where)
                add(w.subTitle(), where)
            if isinstance(w, QMenu):
                menu(w, where)

    import gui
    win = gui.MainWindow()
    win.set_advanced(True)                 # the rarely needed settings: their texts count too
    from adaptive import Expander
    for e in win.findChildren(Expander):   # folded settings: their texts count too
        e.btn.setChecked(True)
    for _i, _name, _page in win.each_page():
        walk(win, "settings window")
    for width in (1200, 800, 500):        # bars, figures in the buttons, one column
        win.resize(width, 700)
        app.processEvents()
        walk(win, "settings window")
    for words in ("box", "zzz", "profile"):       # the search: results, nothing found, on another page
        win.find(words)
        walk(win, "settings window")
    win.find("")
    win.set_advanced(False)
    QSystemTrayIcon.isSystemTrayAvailable = staticmethod(lambda: True)
    import companion
    tray = gui.make_tray(app, companion.Panel(send=lambda *a: None, run=lambda *a: None))
    menu(tray.contextMenu(), "tray menu")
    add(tray.toolTip(), "tray menu")
    win.close()

    # the main window: before an area is picked, then with one picked and a line being fixed
    status = {"auto": True, "hidden": False, "region": [0, 0, 800, 200], "screen": "DP-1", "busy": True,
              "capture": "portal", "stale": True}
    answers = {"status": None}
    panel = companion.Panel(send=lambda cmd, t=0: answers.get(cmd, "ok") if cmd in answers else "ok",
                            run=lambda *a: None)
    panel.timer.stop()
    panel.resize(440, 1400)                   # room for the earlier lines, whatever the font of this PC
    panel._fill_lang_menu()
    walk(panel, "panel")
    for a in panel.menuBar().actions():       # the menus are not children the walk finds
        menu(a.menu(), "panel")
    answers.update(status=json.dumps(status), lines=json.dumps([{"orig": "はい", "tr": "OK"}, {"orig": "ミ", "tr": "OK"}]))
    panel.refresh()
    panel.choose_line("ミ")                    # the chosen line shows its own buttons
    walk(panel, "panel")
    panel._fill_change_menu()
    for m in (panel.change_menu, panel.card.tools.more_btn.menu(), panel.line_rows()[0].tools.more_btn.menu()):
        menu(m, "panel")
    d = panel.correct(panel.lines[0])
    walk(d, "panel")
    d.close()
    d = companion.ReportDialog(panel)
    walk(d, "panel")
    d.close()
    for a in panel.running_acts:
        add(a.text(), "panel")
        add(a.toolTip(), "panel")
    panel.close()

    import firstrun as setup
    wiz = setup.Setup()
    for pid in wiz.pageIds():
        page = wiz.page(pid)
        try:
            page.initializePage()
        except Exception:  # noqa: BLE001 - a page that needs a real PC: its built texts still count
            pass
        walk(page, "setup window")
    for b in (QWizard.BackButton, QWizard.NextButton, QWizard.FinishButton, QWizard.CancelButton):
        add(wiz.buttonText(b), "setup window")
    wiz.close()

    import quickstart
    q = quickstart.QuickStart()
    walk(q, "setup window")
    q.close()

    import shortcutsdialog
    dlg = shortcutsdialog.ShortcutsDialog(None)
    walk(dlg, "shortcuts dialog")
    dlg.close()
    return [{"text": t, "where": w} for t, w in found.items()]


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")      # (Windows in English prints in cp1252, which has no "✓")
    print(json.dumps(collect(sys.argv[1]), ensure_ascii=False))
