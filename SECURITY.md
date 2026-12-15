# Security

## Reporting a problem

Please **don't** open a public issue for a security problem. Use GitHub's private reporting instead:
[Report a vulnerability](https://github.com/malnon-labs/lenslate/security/advisories/new). Include what an
attacker could do and how to reproduce it. You'll get an answer as soon as possible; lenslate is a one-person
project, so please allow a few days.

Only the newest release gets security fixes.

## Things worth knowing

- **Window capture on KDE.** Plasma 6.8 no longer checks this permission: there, any program you run can take
  screenshots silently, whether lenslate is installed or not. The rest applies to Plasma 6.7 and older. To read a game window without asking every time, the source install gives
  lenslate a small program of its own, which KWin allows to take screenshots. It runs lenslate and nothing else
  (`packaging/launcher.c`). That keeps the permission from being there for any script to pick up; it is no barrier to
  a program set on it, which can edit lenslate's files, or give itself the permission with a desktop file of its own.
  Without a C compiler at install time, and in the AppImage, it is a copy of Python instead, and any script run with
  that copy can take screenshots silently. To revoke the permission, delete
  `~/.local/share/applications/net.local.lenslate-capture.desktop` (the AppImage's:
  `net.local.lenslate-appimage-capture.desktop`) and `~/.local/libexec/lenslate/`. lenslate
  then falls back to Spectacle, which can only read the focused window. Details: [docs/USAGE.md](docs/USAGE.md#platforms).
- **The hook server** (`lenslate serve`) listens on 127.0.0.1 only, and refuses requests that come from web pages.
  A local page (`file://`) or browser extension also needs the server's password, which only the game hooks lenslate
  installs carry (`~/.config/lenslate/hook-token`, readable by you only). Programs on this computer need none: they
  can read that file anyway.
- **Downloads** of the translation models, llama.cpp and kdotool are pinned to one version and checked against a
  recorded checksum. The game-hook downloads (BepInEx, XUnity.AutoTranslator) are not checked yet.
- **Online translators** send the text on screen to that service. They are off by default; see
  [docs/PRIVACY.md](docs/PRIVACY.md).
