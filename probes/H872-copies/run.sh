#!/bin/bash
# run.sh <out folder> [part of a case's name]: the cases of measure.py in three FreeCADs at once.
cd "$(dirname "$0")/../.." && mkdir -p "$1"
for i in 0 1 2; do OUT="$1/$i.txt" ONLY="$2" PART=$i/3 python3 tools/freecad_probe.py --timeout 500 probes/H872-copies/measure.py > "$1/$i.log" 2>&1 & done
wait
cut -c1-330 "$1"/[012].txt
grep -ahE "^Traceback|^  File|Error" "$1"/[012].log
