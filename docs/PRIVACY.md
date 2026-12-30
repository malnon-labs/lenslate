# Privacy: what goes online and what stays on your PC

Short version: lenslate has **no account and no telemetry**, and its update check is off unless you turn it on.
While you play, it reads and translates on your own PC. It only goes online to download the parts you choose, to
translate only if you turn on an online translator yourself, and to look for a new version only if you ask it to.

## What stays on your PC

- **The pictures of your screen.** lenslate captures the area you picked, reads it on your PC and throws the
  picture away. Pictures are only kept if you turn on a debug recording (below) or save a report with
  *Report a problem*, which puts that screen (unless you untick it) into `~/.local/share/lenslate/reports/` on your PC (the newest 50 are kept).
- **The text it reads and its translations**, with the local translators (the processor translators and the
  AI models on your graphics card). Translations are cached in `~/.cache/lenslate/` so a line you've seen
  before shows up instantly. Beside them (`places/`) is which game or folder of pictures each line was seen in, by the
  name of the program or folder, for the Saved page. Window titles are not kept.
- **Your settings, name lists and corrections** (`~/.config/lenslate/`).
- **A crash log**, `~/.cache/lenslate/crash.log` (under 200 KB): when lenslate hits an unexpected error, the error
  and where it happened are appended there, with your home folder written as `~`. It is never sent anywhere. The full
  error message is kept in that file, so it can hold text from your screen or a game's name; next to it,
  `crash.log.share` keeps the same crashes without the messages. The **Copy debug info** entry (Menu > Help)
  and `lenslate debug-info` put the version, desktop, PC parts, main settings and the end of `crash.log.share` on the
  clipboard / screen so you can paste them into a bug report; they hold no game names, read text or keys. Deleting
  `crash.log` clears both.
- **The game hooks.** `lenslate serve` answers only programs on your own PC (127.0.0.1), and it turns away
  requests that come from web pages.

- **Pictures from web pages**, if you use the browser extension. It hands them to lenslate on your PC (native
  messaging) and they are translated like the screen is: locally, unless you chose an online translator. They are only
  saved if you tick *Keep before/after pictures*, into `~/.cache/lenslate/browser-debug/`.

## When lenslate goes online

**1. Downloads.** The setup page shows how much your languages need before anything is fetched. Later, when you choose another
language or quality, lenslate fetches what that needs by itself, in the background, with its progress and a Stop on the Translate page;
a model over 1.2 GB is asked about first. The Linux installer fetches the engine's Python packages (and, without a desktop or with `--yes`, the translators), and
the reader fetches its own models on first use. Other downloads start only when you press a button. (The offline AppImage already
contains the reader and three translators, so it needs none of these unless you add models.)

| What | From |
| --- | --- |
| Translators and AI models | Hugging Face (huggingface.co) |
| The text-reading models | ModelScope (modelscope.cn) and Hugging Face, through the RapidOCR and meikiocr packages |
| The AI model runner (llama.cpp), kdotool on KDE | GitHub (github.com) |
| Python packages for the engine (installer and source install only) | PyPI (pypi.org), through uv from astral.sh |
| BepInEx and XUnity.AutoTranslator (only for `lenslate hook install` on a Unity game) | builds.bepinex.dev, GitHub |
| Graphics-card reading (only for `lenslate ocr-gpu install`, NVIDIA) | PyPI (pypi.org) |
| Piper and its voices (only for `lenslate voice install`) | GitHub, Hugging Face |
| The Chinese and Japanese dictionaries (only for `lenslate dict install`) | mdbg.net (CC-CEDICT), edrdg.org (JMdict) |

These are normal file downloads: the sites see your IP address and which file you asked for, as with any
download.

**2. The update check: off unless you turn it on.** With *Check for updates* on (Settings > System, or
`[general] check_updates = true`) the settings window asks GitHub's public list of lenslate releases once a day;
`lenslate update-check` asks once. It is one plain request: no version, setting or identifier is sent, and nothing
is downloaded or installed.

**3. Online translators: off unless you turn them on.** If you choose Google, Bing, Yandex or DeepL, either
as your translator or as a fallback when the local one fails, then **the text lenslate reads is sent to that
service**. Their own privacy terms apply. The pictures of your screen are never sent; only the text is.
Your DeepL key is kept in your config file, which only your user can read.

## Debug recordings

A debug recording is off by default. When you turn it on, it saves screenshots of the area, the text read
and the translations into `~/.cache/lenslate/debug/` on your PC. It is only shared if you attach it to a bug
report yourself, so look through it first: it contains pictures of your game.

Desktop notifications that pop up inside the area (a chat message, an e-mail) are left out of the reading.
On KDE and on X11 desktops whose notifications are windows (Xfce, MATE, dunst) they are also covered in the
recorded pictures. On Cinnamon, GNOME, Hyprland, Sway and niri, lenslate cannot see where a notification is: only
the lines matching its text are blacked out, so its icon, the sender's name or a picture in it can still be in
a recorded screenshot. Turn on your desktop's Do Not Disturb while recording if that matters.

To recognise notifications, lenslate watches the notifications sent on your session bus (with `dbus-monitor`)
while it runs: their app name and text are kept in memory for a few seconds, only to compare them with what was
read, and are never saved or sent anywhere. Turn this off with `ignore_notifications = false` under [capture].

## Removing everything

**Windows:** uninstall lenslate in Windows' Settings > Apps. It asks whether to delete your
settings, translations and models too; they are in `%APPDATA%\lenslate` and `%LOCALAPPDATA%\lenslate` (the places this
page calls `~/.config/lenslate`, `~/.cache/lenslate` and `~/.local/share/lenslate`).

**Linux:** `./install.sh --uninstall`. Then remove `~/.config/lenslate`,
`~/.cache/lenslate` and `~/.local/share/lenslate` to delete settings, caches, models and recordings.
