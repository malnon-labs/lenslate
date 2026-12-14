#!/usr/bin/env bash
# Build the optional Rust module and put it next to the app's Python files, where textflow.py finds it.
#
#   native/build.sh <app folder> [python]      python: the one that will run lenslate (default python3), 3.12+
#
# Needs Rust (cargo); the crates are the versions in Cargo.lock. Used by install.sh, packaging/build-appimage.sh
# and CI. lenslate gives the same results without the module, only slower.
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DEST="$(cd "$1" && pwd)"
PY="${2:-python3}"
export CARGO_TARGET_DIR="${CARGO_TARGET_DIR:-$HERE/target}"

PYO3_PYTHON="$(command -v "$PY")" PYO3_BUILD_EXTENSION_MODULE=1 \
  cargo build --release --locked --quiet --manifest-path "$HERE/Cargo.toml"

OUT="$DEST/lenslate_native.abi3.so"
# a new file moved into place: a running lenslate keeps the old one open
cp "$CARGO_TARGET_DIR/release/liblenslate_native.so" "$OUT.new"
mv -f "$OUT.new" "$OUT"
if ! "$PY" -c 'import sys; sys.path.insert(0, sys.argv[1]); import lenslate_native' "$DEST"; then
  rm -f "$OUT"
  echo "the built module does not load in $PY" >&2
  exit 1
fi
