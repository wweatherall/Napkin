#!/bin/sh
set -eu

repo=$(git rev-parse --show-toplevel)
sources="$repo/probes/H303-guides-in-freecad"
freecad=${FREECAD:-/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd}
drawing_python=${DRAWING_PYTHON:-"$(dirname "$freecad")/python"}
if [ ! -x "$drawing_python" ]; then
    drawing_python=$(command -v python3)
fi
mkdir -p "$repo/scratch"
run=$(mktemp -d "$repo/scratch/h303-guides.XXXXXX")
mkdir "$run/tmp"
cp "$sources/probe.py" "$run/probe.py"
printf 'Probe output in %s\n' "$run"
GUIDE_PROBE_REPO="$repo" GUIDE_PROBE_OUT="$run" GUIDE_PROBE_DRAWING_PYTHON="$drawing_python" \
    TMPDIR="$run/tmp/" "$freecad" -u "$run/user.cfg" -s "$run/system.cfg" "$run/probe.py" \
    > "$run/freecad.log" 2>&1
# freecadcmd can return zero even when loading the script raised an exception.
if [ ! -s "$run/results.json" ]; then
    tr '\r' '\n' < "$run/freecad.log" | sed '/^[[:space:]]*(.*%)/d' | tail -40 >&2
    exit 1
fi
