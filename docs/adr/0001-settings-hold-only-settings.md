# 1. The settings window holds only settings; tools get their own windows

Date: 2026-12-18. Status: accepted (built on branch ui-0.6-companion); the separate tool windows are superseded by ADR 0002 (one window, design B).

## Context

After the main window became the companion panel, the settings window was still the old app: nine pages mixing
options with tools (translate a folder of pictures, fix saved lines, install game hooks, download models), a
sidebar that folded to emoji below 980 px, a permanent help bar, and the same actions reachable from several places
under different names. The owner: "Settings is just the whole old app".

## Decision

- Settings = persistent options only, six plain categories (docs/SPEC-0.6-settings.md chunk 1), names always shown.
- Tools become their own small windows opened from the main window's menus (File, Edit, Tools) and the tray.
- Changes apply instantly; messages in a strip that appears only when needed; help in tooltips (also on keyboard
  focus) instead of a bar.
- The About information moves to Help > About lenslate.

## Sources

- Microsoft, *Guidelines for app settings*: settings are options that change behaviour and are rarely readjusted;
  actions from the app's workflow do not belong in settings; smart defaults, few settings, changes reflected at once.
  https://learn.microsoft.com/en-us/windows/apps/design/app-settings/guidelines-for-app-settings
- KDE HIG, *Settings*: settings pages for persistent, infrequently changed options; not for acting on a selected
  item; always the same landing page; a dialog window on desktop; common and advanced settings apart, advanced in a
  collapsible group. https://develop.kde.org/hig/platform/settings
- KDE HIG, *Forms*: labels to the left are right-aligned; one column with labels above in narrow windows.
  https://develop.kde.org/hig/patterns-content/form/
- GNOME HIG (configuration): instant apply by default; explicit apply only for groups that need it.
  https://wiki.gnome.org/Design/HIG/Planning/Configuration
- NN/g, *Toggle-switch guidelines*: a switch takes effect at once; do not mix instant controls with ones needing a
  Save button. https://www.nngroup.com/articles/toggle-switch-guidelines/
- Toptal / Uxcel settings UX: group by category, most used first, destructive and rare last, plain one-word names,
  search for long lists. https://www.toptal.com/designers/ux/settings-ux ,
  https://uxcel.com/lessons/settings-best-practices-572
- NN/g, *Closeness of actions and objects*; *Visibility of system status* (see ~/Projects/lenslate-notes/ui-0.6/RESEARCH.md).

## Consequences

- `gui.Window` still builds every page (one controller: jobs, downloads, messages); tool pages are hosted in
  `ToolWindow`s instead of the settings stack.
- Old page names keep working and open the place that has their contents now.
- The settings search covers settings only.
