"""Hotkeys outside KDE: desktop detection, ready-to-paste lines, and the gsettings writer against a fake store."""
import unittest

from tests import ROOT  # noqa: F401 - sets up the scratch folders first
import hotkeys as hk


class FakeSettings:
    """A tiny gsettings: {(schema-or-item, key): text value}."""

    def __init__(self, values):
        self.v = dict(values)

    def __call__(self, verb, where, key=None, value=None):
        if verb == "list-recursively":
            rows = ["%s %s %s" % (s, k, val) for (s, k), val in self.v.items() if s == where]
            if not rows:
                raise RuntimeError("no such schema")
            return "\n".join(rows)
        if verb == "get":
            return self.v.get((where, key), "''" if key != "binding" else "@as []")
        if verb == "set":
            self.v[(where, key)] = value if value.startswith("[") else "'%s'" % value
            return ""
        if verb == "reset":
            self.v.pop((where, key), None)
            return ""
        raise AssertionError(verb)


CIN = "org.cinnamon.desktop.keybindings"


def item(n):
    return "%s.custom-keybinding:/org/cinnamon/desktop/keybindings/custom-keybindings/custom%d/" % (CIN, n)


class Desktops(unittest.TestCase):
    def test_detection(self):
        for env, want in (({"XDG_CURRENT_DESKTOP": "KDE"}, "kde"), ({"XDG_CURRENT_DESKTOP": "X-Cinnamon"}, "cinnamon"),
                          ({"XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}, "gnome"), ({"XDG_CURRENT_DESKTOP": "Hyprland"}, "hyprland"),
                          ({"NIRI_SOCKET": "/run/x"}, "niri"), ({"SWAYSOCK": "/run/s"}, "sway"), ({}, "other")):
            self.assertEqual(hk.desktop(env), want, env)

    def test_lines_for_every_desktop_name_the_commands(self):
        for desk in hk.NAMES:
            text = "\n".join(ln for _h, body in hk.lines(desk, cmd="/x/lenslate") for ln in body)
            for action, what in hk.ACTIONS:      # (Windows: lenslate holds the keys itself, no command is run)
                want = {"niri": '"%s"' % action, "windows": what}.get(desk, "lenslate %s" % action)
                self.assertIn(want, text, desk)
        self.assertIn("bind = CTRL ALT, Z, exec, /x/lenslate main", hk.lines("hyprland", cmd="/x/lenslate")[0][1][0])
        self.assertIn("bindsym Ctrl+Mod1+z exec /x/lenslate main", hk.lines("sway", cmd="/x/lenslate")[0][1][0])


class Cinnamon(unittest.TestCase):
    def test_free_keys_are_used_and_removed_again(self):
        gs = FakeSettings({(CIN, "custom-list"): "['custom0']", (item(0), "name"): "'Terminal'",
                           (item(0), "command"): "'xterm'", (item(0), "binding"): "['<Super>t']",
                           (CIN + ".wm", "x"): "['<Super>x']"})
        gs.v[(CIN, "expo")] = "@as []"
        out = hk.install("cinnamon", gs, cmd="/x/lenslate")
        self.assertIn("Ctrl+Alt+Z", out)
        self.assertEqual(gs.v[(CIN, "custom-list")], "['custom0', 'custom1', 'custom2']")
        self.assertEqual(gs.v[(item(1), "binding")], "['<Primary><Alt>z']")
        self.assertEqual(gs.v[(item(1), "command")], "'/x/lenslate main'")
        self.assertEqual(gs.v[(item(0), "command")], "'xterm'")                 # someone else's: untouched
        hk.install("cinnamon", gs, cmd="/x/lenslate")                            # again: replaced, not doubled
        self.assertEqual(len(hk.custom_ids(hk.GS["cinnamon"], gs)), 3)
        self.assertEqual(hk.remove("cinnamon", gs), 2)
        self.assertEqual(gs.v[(CIN, "custom-list")], "['custom0']")
        self.assertEqual(gs.v[(item(0), "binding")], "['<Super>t']")

    def test_taken_keys_move_to_the_next_set(self):
        gs = FakeSettings({(CIN, "custom-list"): "@as []", (CIN, "some-action"): "['<Control><Alt>x']"})
        out = hk.install("cinnamon", gs, cmd="/x/lenslate")
        self.assertIn("some-action", out)
        self.assertEqual(gs.v[(item(0), "binding")], "['<Primary><Alt><Shift>F9']")
        self.assertEqual(gs.v[(CIN, "some-action")], "['<Control><Alt>x']")

    def test_installing_again_leaves_the_keys_somebody_has(self):
        """The four keys from before the main key, and keys of one's own."""
        for keys in (hk.FOUR, {"main": "Ctrl+Alt+Up", "actions": "Ctrl+Alt+L"}):
            gs = FakeSettings({(CIN, "custom-list"): "@as []"})
            hk.apply("cinnamon", keys, gs, cmd="/old/lenslate")
            self.assertIn("stay", hk.install("cinnamon", gs, cmd="/new/lenslate"))
            self.assertEqual({a: k for a, k in hk.current("cinnamon", gs).items() if k}, keys)
            self.assertIn("/new/lenslate", gs.v[(item(0), "command")])

    def test_installing_again_leaves_a_key_lenslate_cannot_read(self):
        gs = FakeSettings({(CIN, "custom-list"): "@as []"})
        hk.apply("cinnamon", hk.DEFAULTS, gs, cmd="lenslate")
        gs.v[(item(0), "binding")] = "['<Primary>grave']"
        hk.install("cinnamon", gs, cmd="lenslate")
        self.assertEqual(gs.v[(item(0), "binding")], "['<Primary>grave']")

class StoreMismatch(unittest.TestCase):
    def test_reads_from_another_database_change_nothing(self):
        """Writes reach the desktop, reads come from an empty file (other XDG_CONFIG_HOME): stop before writing."""
        real = FakeSettings({(CIN, "custom-list"): "['custom0']", (item(0), "name"): "'Flameshot'",
                             (item(0), "command"): "'flameshot gui'", (item(0), "binding"): "['KP_Divide']"})
        empty = FakeSettings({})

        def split(verb, where, key=None, value=None):
            return (empty if verb in ("get", "list-recursively") else real)(verb, where, key, value)
        before = dict(real.v)
        with self.assertRaises(RuntimeError):
            hk.install("cinnamon", gs=split, cmd="lenslate")
        with self.assertRaises(RuntimeError):
            hk.remove("cinnamon", gs=split)
        self.assertEqual(real.v, before)



class ChangeKeys(unittest.TestCase):
    """The settings window's "Keyboard shortcuts" dialog: parse, check, apply (Cinnamon fake, KDE fake bus)."""

    def test_parse_and_spellings(self):
        self.assertEqual(hk.normal("<Primary><Alt>z"), "Ctrl+Alt+Z")
        self.assertEqual(hk.normal("ctrl+shift+alt+f12"), "Ctrl+Alt+Shift+F12")
        self.assertEqual(hk.gtk_key(*hk.parse("Super+PgUp")), "<Super>Page_Up")
        self.assertEqual(hk.from_qt_code(hk.qt_code("Ctrl+Alt+Up")), "Ctrl+Alt+Up")
        self.assertIsNotNone(hk.usable("Shift+Z"))
        self.assertIsNone(hk.usable("F9"))
        with self.assertRaises(ValueError):
            hk.parse("Hyper+Q")

    def test_cinnamon_set_and_read_back(self):
        gs = FakeSettings({(CIN, "custom-list"): "['custom0']", (item(0), "name"): "'Terminal'",
                           (item(0), "command"): "'xterm'", (item(0), "binding"): "['<Primary><Alt>t']",
                           (CIN + ".wm", "x"): "['<Super>x']"})
        gs.v[(CIN, "expo")] = "@as []"
        hk.install("cinnamon", gs, cmd="/x/lenslate")
        self.assertEqual(hk.current("cinnamon", gs), hk.DEFAULTS)
        hk.apply("cinnamon", dict(hk.FOUR, main=""), gs, cmd="/x/lenslate")
        bad = hk.conflicts("cinnamon", {"select": "Ctrl+Alt+T", "now": "Ctrl+Alt+C"}, gs)
        self.assertIn("Terminal", bad["select"])                    # someone else's key
        self.assertIn("auto refresh", bad["now"])                   # lenslate's own "auto" keeps Ctrl+Alt+C
        with self.assertRaises(RuntimeError):
            hk.apply("cinnamon", {"select": "Ctrl+Alt+T"}, gs, cmd="/x/lenslate")
        self.assertEqual(hk.current("cinnamon", gs)["select"], "Ctrl+Alt+Z")   # nothing changed
        hk.apply("cinnamon", {"select": "Super+F9", "toggle": ""}, gs, cmd="/x/lenslate")
        now = hk.current("cinnamon", gs)
        self.assertEqual((now["select"], now["now"], now.get("toggle")), ("Super+F9", "Ctrl+Alt+X", None))
        self.assertIn("'xterm'", gs.v.values())                    # the user's own shortcut is untouched

    def test_kde_through_a_fake_bus(self):
        keys = {"net.local.lenslate-main.desktop": [hk.qt_code("Ctrl+Alt+Z")]}
        owners = {hk.qt_code("Meta+E"): [("org.kde.dolphin.desktop", "Dolphin: Dolphin")]}

        def bus(method, *args):
            if method == "shortcut":
                got = keys.get(args[2], [])
                return ["ai", str(len(got))] + [str(c) for c in got]
            if method == "setForeignShortcut":
                keys[args[2]] = [int(c) for c in args[7:7 + int(args[6])]]
                return []
            if method == "owners":
                return owners.get(args[0], [])
            if method in ("doRegister", "getComponent"):
                return []
            raise AssertionError(method)
        self.assertEqual(hk.current("kde", bus=bus)["main"], "Ctrl+Alt+Z")
        self.assertEqual(hk.conflicts("kde", {"auto": "Meta+E"}, bus=bus), {"auto": "Dolphin: Dolphin"})
        import tempfile
        old = hk.APPS
        hk.APPS = tempfile.mkdtemp()
        try:
            hk.apply("kde", {"now": "Ctrl+Alt+X"}, bus=bus, cmd="/x/lenslate")
        finally:
            hk.APPS = old
        self.assertEqual(hk.current("kde", bus=bus)["now"], "Ctrl+Alt+X")


class ExtraHotkeyTests(unittest.TestCase):
    def test_extra_lines_for_every_desktop_name_the_three_commands(self):
        import hotkeys
        for desk in ("hyprland", "sway", "i3", "xfce", "mate", "gnome", "cinnamon", "kde", "other"):
            text = "\n".join(l for _h, body in hotkeys.extra_lines(desk, "lenslate") for l in body)
            for cmd in ("lenslate copy", "lenslate speak", "lenslate speak stop"):
                self.assertIn(cmd, text, (desk, cmd))
            self.assertNotIn("select", text, desk)
            self.assertNotIn("peek", text, desk)

    def test_extra_headings_never_offer_hotkeys_install(self):
        """`hotkeys install` adds only the default keys: the extras' headings must not say it adds them."""
        import hotkeys
        for desk in ("gnome", "cinnamon", "kde"):
            heads = " ".join(h for h, _body in hotkeys.extra_lines(desk, "lenslate"))
            self.assertNotIn("hotkeys install", heads, desk)
            self.assertNotIn("installer adds", heads, desk)
        self.assertIn("hotkeys install", " ".join(h for h, _b in hotkeys.lines("cinnamon", "lenslate")))

    def test_niri_spawns_each_word_apart(self):
        import hotkeys
        text = "\n".join(l for _h, body in hotkeys.extra_lines("niri", "lenslate") for l in body)
        self.assertIn('spawn "lenslate" "speak" "stop";', text)
        self.assertIn('spawn "lenslate" "copy";', text)

    def test_the_default_commands(self):
        import hotkeys
        self.assertEqual([a for a, _w in hotkeys.ACTIONS], ["main", "now"])
        text = "\n".join(l for _h, body in hotkeys.lines("sway", "lenslate") for l in body)
        self.assertNotIn("peek", text)

    def test_line_actions_is_optional(self):
        """No key unless the user gives it one; then it is kept like the others."""
        import hotkeys as hk
        self.assertIn("actions", [a for a, _w in hk.OPTIONAL])
        self.assertNotIn("actions", hk.DEFAULTS)
        gs = FakeSettings({(CIN, "custom-list"): "@as []"})
        hk.apply("cinnamon", dict(hk.DEFAULTS, actions=""), gs, cmd="lenslate")
        self.assertEqual(hk.current("cinnamon", gs), hk.DEFAULTS)
        hk.apply("cinnamon", dict(hk.DEFAULTS, actions="Ctrl+Alt+L"), gs, cmd="lenslate")
        self.assertEqual(hk.current("cinnamon", gs), dict(hk.DEFAULTS, actions="Ctrl+Alt+L"))
        self.assertEqual(list(hk.conflicts("cinnamon", {"actions": hk.DEFAULTS["now"]}, gs)), ["actions"])

    def test_the_shortcuts_dialog_has_it_without_a_key(self):
        from unittest import mock
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication(["t"])
        import shortcutsdialog as sd
        with mock.patch.object(sd.hk, "current", return_value=None):
            d = sd.ShortcutsDialog(desk="sway")
        self.assertEqual(d.chosen()["actions"], "")
        d.take("four")
        self.assertEqual(d.chosen()["actions"], "")

    def test_extra_keys_do_not_clash_with_the_ready_sets(self):
        import hotkeys
        taken = {k.rsplit("+", 1)[-1] for _v, _n, keys in hotkeys.SETS for k in keys.values()}
        self.assertFalse(set(hotkeys.EXTRA_KEYS) & taken)
