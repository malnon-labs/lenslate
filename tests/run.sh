#!/bin/bash
# Every test file in a process of its own, a few at a time: tests/run.sh [python] [how many at a time]
# (In one process the windows of all tests pile up until Qt crashes; lenslate itself never opens that many.)
cd "$(dirname "$0")/.." || exit 1
export PY="${1:-python3}" QT_QPA_PLATFORM="${QT_QPA_PLATFORM:-offscreen}"
one() {
  m="${1%.py}"
  if out="$("$PY" -X utf8 -m unittest "${m//\//.}" 2>&1)"; then grep '^Ran' <<<"$out" | sed "s|$| $1|"
  else echo "$out"; echo "FAILED $1"; exit 1; fi
}
export -f one
printf '%s\n' tests/test_*.py | xargs -P "${2:-4}" -I{} bash -c 'one {}'
