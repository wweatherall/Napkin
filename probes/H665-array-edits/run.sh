#!/bin/bash
# Run a probe script in an isolated freecadcmd: probes/H665-array-edits/run.sh structure.py (its output only)
HERE=$(cd "$(dirname "$0")" && pwd -P)
T=$(mktemp -d)
H665_OUT="$T/out.txt" H665_WORKER="$HERE/../../worker" /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u "$T/u.cfg" -s "$T/s.cfg" "$HERE/$1" > "$T/log.txt" 2>&1
cat "$T/out.txt"; tr "\r" "\n" < "$T/log.txt" | grep -E "Traceback|Exception while|Error" | grep -v 3Dconnexion | head
