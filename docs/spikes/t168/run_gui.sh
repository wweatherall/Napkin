#!/bin/bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../.." && pwd)"
export NAPKIN_ARRAY_TRIAL="$root/scratch/t168"
export NAPKIN_ARRAY_TRIAL_SOURCE="$here"
mkdir -p "$NAPKIN_ARRAY_TRIAL"
rm -f "$NAPKIN_ARRAY_TRIAL/gui-passed" "$NAPKIN_ARRAY_TRIAL/gui-details"
: "${FREECADGUI:=/Applications/FreeCAD.app/Contents/MacOS/FreeCAD}"
"$FREECADGUI" -u "$NAPKIN_ARRAY_TRIAL/gui-user.cfg" -s "$NAPKIN_ARRAY_TRIAL/gui-system.cfg" \
    "$here/gui.FCMacro" >"$NAPKIN_ARRAY_TRIAL/gui.log" 2>&1
if ! test -f "$NAPKIN_ARRAY_TRIAL/gui-passed"; then
    grep -A16 -E '^Traceback|^Reading failed|^Exception' "$NAPKIN_ARRAY_TRIAL/gui.log" | tail -30
    exit 1
fi
cat "$NAPKIN_ARRAY_TRIAL/gui-details"
cat "$NAPKIN_ARRAY_TRIAL/gui-passed"
