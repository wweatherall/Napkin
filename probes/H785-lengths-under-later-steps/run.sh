#!/bin/bash
# probes/H785-lengths-under-later-steps/run.sh <script.py> <case ...>: each case in its own freecadcmd, at the same time, printed in order.
# NAPKIN_ROOT picks another checkout (main, to see the bug).
HERE=$(cd "$(dirname "$0")" && pwd -P); T=$(mktemp -d); S=$1; shift
for c in "$@"; do
  mkdir -p "$T/$c"
  CASES="$c" /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u "$T/$c/user.cfg" -s "$T/$c/system.cfg" "$HERE/$S" > "$T/$c.log" 2>&1 &
done
wait
for c in "$@"; do grep -v '%)' "$T/$c.log" | grep -v -e '^$' -e 3Dconnexion -e '^NOTICE: Addon' -e '^FreeCAD' -e '^(C) ' -e '^Recompute\.'; done
