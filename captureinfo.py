"""Which screen-capture method lenslate uses on this desktop, and what the user should know about it.

One place for the choice (lenslate.py asks platform()) and for the guidance texts: the settings window (Overlay
page), `lenslate capture`, the notification before the desktop's share dialog, and docs/CAPTURE.md all say the same.
"""
import os

import config as cfgmod
import plat


def platform():
    """"windows", "x11", "portal" or "kwin". LENSLATE_PLATFORM=x11|wayland forces the session type for a test;
    [capture] backend = "portal" forces the portal on KDE."""
    if plat.WIN:
        return "windows"
    forced = os.environ.get("LENSLATE_PLATFORM")
    if forced == "x11" or (forced != "wayland" and not os.environ.get("WAYLAND_DISPLAY")
                           and bool(os.environ.get("DISPLAY"))):
        return "x11"
    if cfgmod.get("capture.backend") == "portal" or "KDE" not in os.environ.get("XDG_CURRENT_DESKTOP", "KDE").upper():
        return "portal"
    return "kwin"


PORTAL_CHOICE = ("Game fills the screen (fullscreen or borderless)? Share the game WINDOW: the cards stay up and "
                 "automatic translation works. Game in a smaller window? Share the whole SCREEN: a shared window "
                 "that is smaller than the screen puts the cards in the wrong place.")

GUIDES = {
    "windows": {
        "title": "Windows window capture",
        "summary": "lenslate reads the game window directly (its own picture: the cards are never in it, and other "
                   "windows on top do not matter).",
        "tips": [
            "Play windowed or borderless. Over a game in exclusive fullscreen Windows shows no other window, so the "
            "cards would stay out of sight.",
            "After dragging a box, click the game once, so lenslate knows which window the box belongs to. "
            "Clicking the game in the picker needs nothing more.",
            "Some games give no picture of their own: lenslate then reads the screen where the game is, only while "
            "nothing covers it. The cards are missing from screenshots and recordings meanwhile.",
            "A game that runs as administrator can only be read when lenslate runs as administrator too.",
            "A minimised game cannot be read.",
        ],
    },
    "kwin": {
        "title": "KDE window capture",
        "summary": "lenslate reads the game window directly through KDE (about 20 ms, also when the window is "
                   "not focused; the cards are never in the picture).",
        "tips": [
            "Any window size works: windowed, borderless or fullscreen.",
            "After dragging a box, click the game once, so lenslate knows which window the box belongs to. "
            "Clicking the game in the picker needs nothing more.",
            "If lenslate was not installed with install.sh (no capture permission), it falls back to Spectacle: "
            "only the focused window is read and automatic translation pauses when you click elsewhere.",
        ],
    },
    "x11": {
        "title": "X11 window capture",
        "summary": "lenslate reads the game window through the X server (its own picture: the cards are never "
                   "in it, and other windows on top do not matter).",
        "tips": [
            "Any window size works: windowed, borderless or fullscreen.",
            "After dragging a box, click the game once, so lenslate knows which window the box belongs to. "
            "Clicking the game in the picker needs nothing more.",
            "Without a compositor (some lightweight desktops) the cards are solid instead of see-through.",
            "A minimised game cannot be read.",
        ],
    },
    "portal": {
        "title": "Screen sharing (desktop portal)",
        "summary": "Your desktop asks once which window or screen lenslate may see, and remembers the answer. "
                   "The desktop does not tell lenslate WHERE a shared window is, so what you share matters:",
        "tips": [
            PORTAL_CHOICE,
            "Shared screen: the cards switch off for a moment whenever lenslate reads (they would be read "
            "otherwise), and automatic translation is not offered - press the Translate now hotkey when the "
            "text changes.",
            "Several monitors: share the monitor the game is on, and pick the area on that monitor.",
            "Picked the wrong thing, or changed how the game is shown? Choose again: the button here, or "
            "`lenslate share`.",
            "Needs a desktop with layer-shell for the cards (Hyprland, Sway, niri, KDE). GNOME has none: the "
            "cards cannot be shown there yet.",
        ],
    },
}


def guide(method=None):
    return GUIDES[method or platform()]


def text(method=None):
    """The guide as plain text (command line)."""
    g = guide(method)
    return "%s\n%s\n%s" % (g["title"], g["summary"], "\n".join("- " + t for t in g["tips"]))


if __name__ == "__main__":
    print(text())
