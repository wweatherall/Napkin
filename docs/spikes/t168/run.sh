#!/bin/bash
set -eu
here="$(cd "$(dirname "$0")" && pwd)"
root="$(cd "$here/../../.." && pwd)"
export NAPKIN_ARRAY_TRIAL="$root/scratch/t168"
export NAPKIN_ARRAY_TRIAL_SOURCE="$here"
mkdir -p "$NAPKIN_ARRAY_TRIAL"
: "${FREECADCMD:=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd}"
"$FREECADCMD" -u "$NAPKIN_ARRAY_TRIAL/user.cfg" -s "$NAPKIN_ARRAY_TRIAL/system.cfg" "$here/trial.py" \
    >"$NAPKIN_ARRAY_TRIAL/trial.log" 2>&1
# freecadcmd can return zero after a Python exception.
tr '\r' '\n' <"$NAPKIN_ARRAY_TRIAL/trial.log" >"$NAPKIN_ARRAY_TRIAL/trial-lines.log"
if ! grep -q '^ARRAY TRIAL PASSED' "$NAPKIN_ARRAY_TRIAL/trial-lines.log"; then
    grep -E 'CHECK|FAILED|Exception|Error|trial.py|Assertion' "$NAPKIN_ARRAY_TRIAL/trial-lines.log" | tail -30
    exit 1
fi
grep -E '^(CHECK |ARRAY TRIAL |STEP object)' "$NAPKIN_ARRAY_TRIAL/trial-lines.log"
