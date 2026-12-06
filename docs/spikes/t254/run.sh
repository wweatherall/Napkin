#!/bin/bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../.." && pwd)"
export NAPKIN_STRUCTURE_SOURCE="$here"
export NAPKIN_STRUCTURE_OUT="$root/scratch/t254"
export TMPDIR="$NAPKIN_STRUCTURE_OUT"
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$NAPKIN_STRUCTURE_OUT"
cd "$root"
case "${1:-}" in
    --gui)
        program="${FREECADGUI:-/Applications/FreeCAD.app/Contents/MacOS/FreeCAD}"
        script="$here/tree.FCMacro"
        log="$NAPKIN_STRUCTURE_OUT/gui.log"
        report="$NAPKIN_STRUCTURE_OUT/gui-results.md"
        prefix=gui
        ;;
    "")
        program="${FREECADCMD:-/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd}"
        script="$here/build.py"
        log="$NAPKIN_STRUCTURE_OUT/build.log"
        report="$NAPKIN_STRUCTURE_OUT/tables.md"
        prefix=cmd
        ;;
    *) echo "Usage: $0 [--gui]" >&2; exit 2 ;;
esac
rm -f "$report"
status=0
"$program" -u "$NAPKIN_STRUCTURE_OUT/$prefix-user.cfg" -s "$NAPKIN_STRUCTURE_OUT/$prefix-system.cfg" "$script" >"$log" 2>&1 || status=$?
# FreeCAD can exit successfully after a Python exception.
if [ "$status" -ne 0 ] || [ ! -s "$report" ]; then
    tr '\r' '\n' <"$log" | tail -60 >&2
    exit 1
fi
cat "$report"
