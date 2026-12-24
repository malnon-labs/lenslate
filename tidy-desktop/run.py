"""Starts lenslate with the Tidy desktop window: python3 tidy-desktop/run.py (start.sh finds the right Python).

It is lenslate's own start (gui.main: the tray icon, the setup, the messages) with another window class. Nothing of
lenslate's is changed: the same settings file, the same downloads, the same translating program."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [os.path.dirname(HERE), HERE]


def use_installed_core(gui):
    """The translating program is the installed lenslate when there is one: on KDE only that one may read the screen
    (install.sh asks KWin for it), and the hotkeys start it too. Without one, this folder's copy runs."""
    own = gui.lenslate_cmd

    def cmd(*args):
        return [gui.LENSLATE] + list(args) if os.access(gui.LENSLATE, os.X_OK) else own(*args)
    gui.lenslate_cmd = cmd


def main(args):
    os.environ.pop("QT_WAYLAND_SHELL_INTEGRATION", None)
    import config as cfgmod
    cfgmod.migrate()
    cfgmod.repair()              # (a mistake in config.toml: back to the settings that worked, as lenslate does)
    cfgmod.private_folders()
    import debuginfo
    debuginfo.install("tidy-desktop window")
    import companion
    import gui
    import window
    use_installed_core(gui)
    window.offer_undo(gui)
    companion.Panel = window.TidyDesktop      # gui.main makes its window from this name
    return gui.main(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
