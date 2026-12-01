#!/bin/sh
# Rerun: probes/H270-placement-inventory/run.sh [checkout] [CASES=a,b]  -> the inventory for that checkout's worker.
REPO=${1:-$(cd "$(dirname "$0")/../.." && pwd)}
FC=/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd
mkdir -p "$REPO/scratch"; CFG=$(mktemp -d "$REPO/scratch/fc.XXXX")
PROBE_REPO=$REPO "$FC" -u "$CFG/u.cfg" -s "$CFG/s.cfg" "$(cd "$(dirname "$0")" && pwd)/inventory.py" 2>&1 \
  | grep -v -e '^FreeCAD ' -e '^(C) ' -e '^FreeCAD is free' -e '^$' -e 'Recompute' -e '^NOTICE' -e '^Error: Failed to open library' \
  | grep -v "$(printf '^\t')"
rm -rf "$CFG"
