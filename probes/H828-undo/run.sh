#!/bin/bash
# probes/H828-undo/run.sh "<modes>" "<models>" "<parts>" [out dir] [lanes]: at most three FreeCADs at once.
cd "$(dirname "$0")/../.." || exit 1
OUT=${4:-$(mktemp -d)}; mkdir -p "$OUT"
for part in $3; do for model in $2; do for mode in $1; do for lane in $(seq 1 ${5:-1}); do echo "$mode $model $part $lane"; done; done; done; done |
  xargs -P 3 -L 1 bash -c 'RESULT="'"$OUT"'/$0-$1-$2-$3.result" MODE=$0 MODEL=$1 PART=$2 LANE=$3/'"${5:-1}"' nice -n 5 python3 tools/lanes.py run -- python3 tools/freecad_probe.py --timeout 400 probes/H828-undo/undo_walk.py > "'"$OUT"'/$0-$1-$2-$3.txt" 2>&1'
for f in "$OUT"/*.txt; do
  r=${f%.txt}.result
  grep -q '^DONE' "$r" 2>/dev/null && cat "$r" || { echo "CRASHED $f"; cat "$r"; grep -A12 -m1 '^Traceback' "$f"; }
done
echo "logs: $OUT"
