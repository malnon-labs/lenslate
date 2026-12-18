# Spec: settings and menus redesign (0.6)

2026-12-18. Follows the new main window (companion panel, style D1). The settings window was still the old main
window: it held tools that are not settings (Pictures, Saved translations, Game hooks, Models, Voices & study,
Help & about) and a permanent help bar. Decision record: [adr/0001-settings-hold-only-settings.md](adr/0001-settings-hold-only-settings.md).

## Principles used (sources in the ADR)

1. Settings hold only settings: persistent options changed rarely. Things you *do* (translate a folder, fix a saved
   line, install a hook, download a model) are commands, reached from the main window's menus.
2. Changes apply at once (no OK / Apply); a change that restarts something says so.
3. 5-7 plain-named categories, most used first; page names always visible (no icons-only sidebar).
4. One place for each thing: no menu item or button reached in two unrelated places with different names.
5. Help on hover and on keyboard focus (tooltip), not in a permanent bar; messages appear only when there is one,
   errors stay until closed.
6. Standard desktop menus: File, Edit, Translate, View, Tools, Settings, Help; "…" when a window opens.

## Chunks (each one testable)

1. **Settings pages.** The settings window has exactly these pages, in this order: Languages & quality, Cards,
   Timing & keys, Appearance, Games & browser, System. No tool lives there.
   - Cards: style, colours, text size, opacity, which cards, placeholder cards, bar on the cards; folded: font, fade in,
     reading tip.
   - Timing & keys: when to look again; the keyboard shortcuts with Change…; remember the area.
   - Appearance: theme, accent, corners, spacing, text size, window language.
   - Games & browser: hook server port, a profile per game; the Firefox add-on.
   - System: how lenslate sees the screen, screen sharing, skip desktop notifications; updates; app-menu entry;
     debug log; files and folders; open config.toml.
2. **Sidebar names at every width** where there is a sidebar; below that the ☰ menu (unchanged).
3. **Tool windows**, each its own window, opened once and raised when asked again:
   Downloads (translation models, voices, dictionaries), Translate pictures (a folder of pictures), Saved
   translations, Game tools (hooks, translate all text, character names).
4. **Old page names** (`--page=`, links) open where their contents are now: models / voices / extras -> Downloads;
   pictures / files -> Translate pictures; fixes -> Saved translations; games / names -> Game tools;
   about / help -> the About window; advanced -> System; overlay -> Cards.
5. **About window** (Help > About lenslate): version, Check for updates now, licences.
6. **Messages**: a message strip floating over the bottom of the window the message belongs to (the window the user
   is in, or was last in; the panel when no lenslate window is in use), so the page never moves when one appears;
   info hides itself, an error stays until closed. No permanent help bar; keyboard focus shows the control's explanation as a tooltip.
7. **Main window menus**: File (Pick…, Recent areas, Translate pictures…, Stop lenslate, Close window);
   Edit (Copy …, Saved translations…); Translate (Again, Auto, Cards, Stop, Read aloud, Stop reading, Report…);
   View (Theme, Appearance…); Tools (Downloads…, Game tools…); Settings (Translate into, Languages & quality…,
   Keyboard shortcuts…, Choose what to share…, Configure lenslate…); Help (About lenslate, Copy debug info, Open
   reports folder, Run setup again…).
8. **Tray menu** follows the main window: Open lenslate; Pick…, Again, Auto, Cards, Copy translations, Read aloud;
   Quality (Quick / Balanced / Detailed); Configure lenslate…; Stop lenslate; Quit.
