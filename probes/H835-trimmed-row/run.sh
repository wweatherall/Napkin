#!/bin/zsh
# run.sh <out folder> [tree]: each action in its own FreeCAD, three at a time; <out folder>/<action>.txt has its CASE and TIME lines.
cd "$(dirname "$0")/../.." && mkdir -p "$1" && export TREE="${2:-$PWD}"
printf '%s\n' "move another" "middle copy unique" "five unique" "delete the first" "detach" | xargs -P 3 -I{} zsh -c \
  'OUT="$1/${2// /-}.txt" ONLY="$2" python3 tools/freecad_probe.py --timeout 500 probes/H835-trimmed-row/trimmed_row.py > "$1/${2// /-}.log" 2>&1' _ "$1" {}
cat "$1"/*.txt
