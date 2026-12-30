<p align="center">
  <img src="packaging/lenslate.svg" alt="lenslate" width="112">
</p>

<h1 align="center">lenslate</h1>

<p align="center">
  Play games in languages you don't read, on Linux and Windows.<br>
  lenslate reads the text on your screen and paints the translation right on top of it, on your own PC.
</p>

<p align="center">
  <a href="LICENSE"><img alt="Licence: GPL-3.0-or-later" src="https://img.shields.io/github/license/malnon-labs/lenslate"></a>
  <a href="https://github.com/malnon-labs/lenslate/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/malnon-labs/lenslate"></a>
  <img alt="Platform: Linux and Windows" src="https://img.shields.io/badge/platform-Linux%20%7C%20Windows-informational">
</p>

<p align="center">🇬🇧 <b>English</b> · 🇨🇳 <a href="README.zh-CN.md">简体中文</a> · 🇧🇷 <a href="README.pt-BR.md">Português (Brasil)</a> · 🇪🇸 <a href="README.es.md">Español</a> · 🇯🇵 <a href="README.ja.md">日本語</a> · 🇰🇷 <a href="README.ko.md">한국어</a> · 🇷🇺 <a href="README.ru.md">Русский</a></p>

<p align="center"><img src="screenshots/hero.png" alt="A Japanese RPG Maker game's dialogue, and the same screen with lenslate's English boxes on top" width="900"></p>
<p align="center"><sub><a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a> (a free Japanese-only RPG), translated on the PC by PLaMo 3 Translate.</sub></p>

lenslate is for games that aren't translated into your language: 🇯🇵 Japanese-only indie and doujin games,
🇨🇳 Chinese games, and English games for 🇧🇷 Brazilian and Portuguese-speaking players. It works on manga, comics
and screenshots too.
Click the game once (or draw a box around just the text) and lenslate keeps it translated as you play: menus, dialogue and item
descriptions show up in your language in the same place, a bit like Google Lens but live.

**Made for Linux first**, now also for Windows. Windows already has several tools like this. lenslate is built for Linux desktops
(KDE Plasma on Wayland and X11 desktops so far) and draws its boxes above fullscreen games, also on Wayland.

- **The translation sits on the text.** No second window and no subtitle bar. Each piece of text gets a box
  with its translation, in the same place and about the same size.
- **Private, runs on your PC.** Reading and translating happen on your own computer, with no account and no
  internet needed once it is set up. Online translators (Google, DeepL and others) are there if you want them,
  as your main translator or only as a fallback, and are off until you turn them on.
- **Works without a graphics card.** Small translators run on the processor. If you have a graphics card, a
  local AI translation model gives more natural dialogue, and reads the previous lines so it knows who is speaking.
- **Keeps up by itself.** Auto refresh reads only what changed on screen, about once a second, and remembers
  every line it has translated, so a menu you've seen before shows up instantly.
- **Fix it once, fixed for good.** Correct a translation or a character's name and lenslate uses your version
  from then on.
- **Pictures on web pages too.** An experimental Firefox add-on translates the text in manga pages, comics and
  banners in your browser, with the same local translators.
  [How to set it up](docs/USAGE.md#browser-extension-experimental).
- **Optional game plugins (hooks).** For Unity, RPG Maker MV/MZ and Ren'Py games, lenslate can also translate inside the
  game itself instead of over the screen.
- **Books, comics and documents.** Give it a file (EPUB, CBZ, DOCX, subtitles and more) and get a translated copy
  beside it, or paste a text.
- **Your languages:** 🇯🇵 🇨🇳 🇬🇧 🇰🇷 🇷🇺 🇪🇸 🇧🇷, any of them into any other. See [Languages](#languages).

> **Status:** early release. It has been tested on a few setups only and is not polished yet. Expect rough
> edges, and please [report what goes wrong](#reporting-problems).

| | Where |
| --- | --- |
| **Tested** with real games | KDE Plasma 6 (Wayland) · X11 (Linux Mint 22 Cinnamon) · two monitors and 125% display scale |
| **New: Windows 10 / 11** | one PC so far (Windows 11, Radeon RX 580): three Japanese games translated live with version 0.6, in a window and full screen; version 0.7 is not yet tried there, nor is an NVIDIA or Intel card or two monitors |
| **Partly tested** | niri (nested in KDE, with a test picture) · screen sharing on other Wayland desktops (tried on KDE only) · game hooks (RPG Maker MZ in one real game; Unity and Ren'Py in test folders only) · the browser add-on (Firefox on Fedora only) · the installer (clean Fedora, Debian, Ubuntu, Arch and openSUSE containers) |
| **Not tried yet** | Hyprland · Sway · games in exclusive fullscreen |
| **Does not work yet** | GNOME on Wayland (it can't show the boxes) |

## Languages

<table>
  <tr><td align="center"><img src="screenshots/ja-en.png" width="760" alt="Japanese to English"><br>🇯🇵 Japanese → 🇬🇧 English<br><sub>PLaMo 3 Translate (graphics card)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/zh-en.png" width="760" alt="Chinese to English"><br>🇨🇳 Chinese → 🇬🇧 English<br><sub>Gemma 4 E2B (graphics card)</sub></td></tr>
  <tr><td align="center"><img src="screenshots/en-pt.png" width="760" alt="English to Portuguese"><br>🇬🇧 English → 🇧🇷 Portuguese (Brazil)<br><sub>OPUS on the processor, no graphics card</sub></td></tr>
</table>

| lenslate reads | 🇯🇵 Japanese · 🇨🇳 Chinese (Simplified and Traditional) · 🇬🇧 English · 🇰🇷 Korean · 🇷🇺 Russian · 🇪🇸 Spanish · 🇧🇷 Portuguese; 14 more as an experiment |
| --- | --- |
| **and translates into** | 🇬🇧 English · 🇨🇳 Chinese (Simplified) · 🇪🇸 Spanish · 🇧🇷 Portuguese (Brazil) · 🇯🇵 Japanese · 🇰🇷 Korean · 🇷🇺 Russian; 55 more as an experiment |

- **With the AI model** on your graphics card, or an online translator, every language it reads can be
  translated into every other. One model covers every pair, not one model per language pair. Gemma, the default,
  does them all; PLaMo has no Portuguese and is best at Japanese ↔ English.
- **Without a graphics card,** small processor translators work from and into English for the seven main languages (and into 20 of the
  experimental ones); the other pairs go through English in two steps. They are literal and weak on lone words (menus come from ready-made
  lists); the AI model reads more naturally.

## All kinds of text

Not only dialogue: menus, status screens, item descriptions, comics and videos with subtitles in the picture get
their boxes too.

<table>
  <tr><th>Original</th><th>With lenslate</th></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en.png" width="400" alt="A statistics screen in English"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-stats-en-zh.png" width="400" alt="The same screen with Chinese boxes"></td>
  </tr>
  <tr><td colspan="2" align="center">Status screen: 🇬🇧 English → 🇨🇳 Chinese<br><sub>Gemma 4 E2B (graphics card)</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en.png" width="400" alt="A settings menu in English"></td>
    <td align="center" valign="middle"><img src="screenshots/sts-settings-en-pt.png" width="400" alt="The same menu with Portuguese boxes"></td>
  </tr>
  <tr><td colspan="2" align="center">Menu: 🇬🇧 English → 🇧🇷 Portuguese (Brazil)<br><sub>OPUS on the processor, no graphics card</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/comic-ja.jpg" width="400" alt="A comic page in Japanese"></td>
    <td align="center" valign="middle"><img src="screenshots/comic-ja-en.jpg" width="400" alt="The same page with English boxes"></td>
  </tr>
  <tr><td colspan="2" align="center">Comic: 🇯🇵 Japanese → 🇬🇧 English<br><sub>PLaMo 3 Translate (graphics card). <a href="https://www.peppercarrot.com">Pepper&amp;Carrot</a> by David Revoy, CC-BY 4.0</sub></td></tr>
  <tr>
    <td align="center" valign="middle"><img src="screenshots/video-ja.jpg" width="400" alt="A film frame with Japanese subtitles"></td>
    <td align="center" valign="middle"><img src="screenshots/video-ja-en.jpg" width="400" alt="The same frame with English boxes"></td>
  </tr>
  <tr><td colspan="2" align="center">Video, while it plays: 🇯🇵 Japanese subtitles → 🇬🇧 English, about 1 second behind<br><sub>PLaMo 3 Translate (graphics card). <a href="https://durian.blender.org">Sintel</a> © Blender Foundation, CC-BY 3.0</sub></td></tr>
</table>

## Download and install

**Windows 10 / 11:** run `lenslate-<version>-setup.exe` (about 200 MB) from the
[Releases page](https://github.com/malnon-labs/lenslate/releases/latest). It installs for you only and needs no
administrator. The file is not code-signed, so Windows may ask once: *More info* > *Run anyway*.
It adds **lenslate** to the Start menu and sets up its keyboard shortcuts; a newer setup updates it, and you remove it in
Windows' *Settings > Apps*.

**Linux:** get `lenslate-<version>.tar.gz` from the [Releases page](https://github.com/malnon-labs/lenslate/releases/latest)
(about 6 MB), then:

```sh
tar xf lenslate-*.tar.gz && cd lenslate-*/
./install.sh
```

The installer adds what's missing from your distribution's own packages (it asks for your password only then),
puts **lenslate** in your app menu and, on KDE, sets up its keyboard shortcuts. `./install.sh --uninstall`
removes it again. Prefer git? `git clone https://github.com/malnon-labs/lenslate.git && cd lenslate && ./install.sh`.

To check the download, get the `.sha256` file from the same release and run
`sha256sum -c lenslate-*.tar.gz.sha256` in the folder that holds both. On Windows, compare it with what
`Get-FileHash lenslate-*-setup.exe` prints in PowerShell.

**No install: AppImages.** The same Releases page has `lenslate-<version>-x86_64.AppImage` (about 360 MB), one
file that runs without installing, and `lenslate-<version>-offline-x86_64.AppImage` (about 1.5 GB) with the 🇯🇵→🇬🇧,
🇨🇳→🇬🇧 and 🇬🇧→🇧🇷 translators already inside, for a PC without internet. Make it executable
(`chmod +x lenslate-*.AppImage`) and start it; the setup window offers to add it to your app menu. On KDE Wayland
the AppImage needs your distribution's Python Qt packages for the overlay (it says which when they are missing).

**Will it run on my system?** lenslate is tested on **KDE Plasma 6 (Wayland)**, **X11 desktops** (Linux Mint
22 Cinnamon) and one **Windows 11** PC (version 0.6). The Linux installer knows Fedora, Arch, Debian 13+, Ubuntu 25.04+, openSUSE and Linux Mint 22. niri is
partly tested, Hyprland and Sway have not been tried yet, and GNOME on Wayland can't show the overlay yet. What
works where: [docs/CAPTURE.md](docs/CAPTURE.md).

## Your first translation

1. Start **lenslate** from your app menu (the Start menu on Windows). The first time, one page asks what you translate, from which
   language and into which one, and shows how much will be downloaded before anything is fetched.
2. Open your game, then click its name in lenslate's window, or click **Choose area…** and then the game, to
   translate all of it (the translations follow the window if it moves), or drag a box around just the text you want.
3. The translation appears on top. Turn on **Auto** to keep it updating as you play, and use
   **Boxes** to hide or show it.

<sub>Inside a game one key does it all: Ctrl+Alt+Z asks what to translate, then turns translating off and on.
Ctrl+Alt+X reads the screen again. They are set up for you on Windows and KDE; for other desktops see [hotkeys in the full guide](docs/USAGE.md#hotkeys-and-commands).</sub>

## A look around

<table>
  <tr>
    <td align="center"><img src="screenshots/translate-page.png" alt="The Translate page" width="380"><br>Everything while you play: the newest line, the languages and the switches</td>
    <td align="center"><img src="screenshots/books-page.png" alt="The Books page" width="380"><br>Books, comics, documents and subtitles from a file</td>
  </tr>
  <tr>
    <td align="center"><img src="screenshots/names.png" alt="Names and terms" width="380"><br>Character names, translated the same way every time</td>
    <td align="center"><img src="screenshots/game.png" alt="A game with boxes" width="380"><br>Story text over the map, translated in place</td>
  </tr>
</table>

The full list of features is in [docs/FEATURES.md](docs/FEATURES.md).

<sub>Game names and art in the screenshots belong to their owners and are shown only to illustrate lenslate:
Risk of Rain 2 (Hopoo Games / Gearbox), Slay the Spire 2 (Mega Crit) and <a href="https://www.freem.ne.jp/win/game/35454">リゲルと3つの魔魂石</a>
(by Chie), whose terms allow screenshots for introducing the game.
Comics: Pepper&amp;Carrot by David Revoy (CC-BY 4.0). Film: Sintel © Blender Foundation (CC-BY 3.0).</sub>

## lenslate or a game-file translator?

Tools like [RuneTranslate](https://runetranslate.itch.io/runetranslate) or Translator++ translate a game by
editing its files: the translation is done once, before you play. When your game's engine is supported, that is
the smoother experience, because nothing extra runs while you play.

lenslate doesn't touch the game at all. Use it when the engine isn't supported, when you can't or don't want to
change the game's files, or for things that aren't games. The price is that reading and translating run while
you play, on your processor or graphics card.

lenslate can also work the other way for a few engines: its optional **game plugins** (hooks) translate *inside* the game
for **Unity** (through XUnity.AutoTranslator), **RPG Maker MV / MZ** and **Ren'Py 7 / 8**. RPG Maker games can
even be translated ahead of time, so every line is there at once. The game's own program is not changed, and lenslate's
server ([`lenslate serve`](docs/USAGE.md#hooks-translation-inside-the-game-no-screen-reading)) has to run while you play: without it the game stays in its original language. The hooks back up every file they change, and
`lenslate hook remove` puts them back. See [Game hooks](docs/USAGE.md#hooks-translation-inside-the-game-no-screen-reading).

## Good to know

- **The first start downloads.** The reading models and translators are fetched once (about 1 GB for one
  language pair).
- **Decorative lettering** (logos, glowing or outlined titles) is often misread. Normal menu and dialogue text
  reads well.
- **Some AI models are for personal use only.** PLaMo and Sugoi are free for personal and non-commercial use;
  lenslate always says which licence a model has before downloading it. All licences: [NOTICE.md](NOTICE.md).
- **New in 0.7:** any of seven languages into any other, and 55 more as an experiment; books, comics, documents and pasted text;
  manga bubbles read column by column; one key for everything; a one-page setup and a simpler window. See the
  [changelog](CHANGELOG.md).

## Reporting problems

Found a bug? [Open an issue](https://github.com/malnon-labs/lenslate/issues/new/choose) and say what happened, what you
expected and in which game. Paste what *Menu > Help > Copy debug info* gives you: the version, your system and the main settings,
without any text lenslate read or game names (`lenslate debug-info` prints the same; add `lenslate selftest` if something does not work at all). A debug recording helps
the most: [how to make one](docs/USAGE.md#troubleshooting--contributing). It contains screenshots of your game,
so look through it before you attach it. See [CONTRIBUTING.md](CONTRIBUTING.md) for more, and
[SECURITY.md](SECURITY.md) for security problems.

## More

- [Using lenslate](docs/USAGE.md): every command, setting, translator and game plugin.
- [Features](docs/FEATURES.md): everything lenslate does.
- [Privacy](docs/PRIVACY.md): what goes online and what stays on your PC. No account, no telemetry.
- [Capture on each desktop](docs/CAPTURE.md): what to share and what to expect on Windows, KDE, X11, Hyprland, Sway, GNOME.
- [Licences of what lenslate downloads](NOTICE.md).

## Licence

[GPL-3.0-or-later](LICENSE).
