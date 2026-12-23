#!/bin/bash
set -eu
dest=viewport/tests/quick/h789_door.gd
test ! -e "$dest"
cp probes/H789-trim-panel/door.gd "$dest"
trap 'rm -f "$dest" "$dest.uid"' EXIT
for theme in dark light; do
  tools/quicktest.sh --section h789_door --appearance="$theme" --shots="$PWD/probes/H789-trim-panel"
done
