#!/bin/bash
# Starts the Tidy desktop window. Needs a Python with Qt (PySide6): the system's, or the one lenslate's installer made.
here="$(cd "$(dirname "$0")" && pwd)"
data="${XDG_DATA_HOME:-$HOME/.local/share}/lenslate"
for py in "$here/.venv/bin/python" python3 "$data/gui/bin/python"; do
  if "$py" -c 'import PySide6.QtWidgets, PySide6.QtNetwork, numpy' 2>/dev/null; then
    exec "$py" "$here/run.py" "$@"
  fi
done
cat >&2 <<END
Tidy desktop needs Python with Qt (PySide6), and none was found. Make one just for it, then run this again:
  python3 -m venv "$here/.venv" && "$here/.venv/bin/pip" install PySide6-Essentials numpy
END
exit 1
