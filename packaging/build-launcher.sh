#!/bin/bash
# build-launcher.sh OUT PYTHON SCRIPT - compile launcher.c into OUT: a program that runs SCRIPT with PYTHON and
# nothing else. Fails (and leaves OUT as it was) without a C compiler or a Python library to load.
set -euo pipefail
[ $# = 3 ] || { echo "usage: $0 OUT PYTHON SCRIPT" >&2; exit 2; }
out="$1" python="$2" script="$3"
cc="$(command -v gcc || command -v cc)" || { echo "no C compiler (install gcc)" >&2; exit 1; }
lib="$("$python" -I -c '
import ctypes, os, sysconfig
name = sysconfig.get_config_var("INSTSONAME") or ""
if not name.startswith("lib") or ".so" not in name:          # a python built without a shared library of its own
    name = "libpython%s.so.1.0" % sysconfig.get_config_var("LDVERSION")
full = os.path.join(sysconfig.get_config_var("LIBDIR") or "", name)
lib = full if os.path.exists(full) else name
ctypes.CDLL(lib).Py_BytesMain
print(lib)')" || { echo "no Python library to load for $python" >&2; exit 1; }
# a text as a C string
c() { local s="${1//\\/\\\\}"; printf '"%s"' "${s//\"/\\\"}"; }
tmp="$out.new"
"$cc" -O2 -o "$tmp" "$(dirname "$0")/launcher.c" -DLENSLATE_PYTHON="$(c "$python")" -DLENSLATE_SCRIPT="$(c "$script")" \
  -DLENSLATE_LIBPYTHON="$(c "$lib")" -ldl
mv -f "$tmp" "$out"
