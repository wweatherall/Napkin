#!/bin/bash
# Run trace.gd on a base commit's viewport and on this checkout's, and diff the request traces and accepted states.
#   probes/H611-request-traces/compare.sh [base-commit]   (default: main)
set -u
ROOT=$(cd "$(dirname "$0")/../.." && pwd -P)
BASE=${1:-main}
GODOT=${GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}
TMP=$(mktemp -d "${TMPDIR:-/tmp}/h611-traces.XXXXXX")
git -C "$ROOT" archive "$BASE" viewport | tar -x -C "$TMP" || exit 1
TRACE="$ROOT/probes/H611-request-traces/trace.gd"
"$GODOT" --headless --path "$TMP/viewport" --script "$TRACE" 2>&1 | grep -v "^Godot Engine" > "$TMP/base.txt"
"$GODOT" --headless --path "$ROOT/viewport" --script "$TRACE" 2>&1 | grep -v "^Godot Engine" > "$TMP/this.txt"
echo "base $BASE: $(grep -c '^- ' "$TMP/base.txt") steps; this checkout: $(grep -c '^- ' "$TMP/this.txt") steps ($TMP)"
diff "$TMP/base.txt" "$TMP/this.txt" && echo "SAME"
