#!/bin/zsh
# run.sh <worker folder> <out folder>: thickness.py's cases with that worker, side by side.
here=${0:A:h}; root=${here:h:h}; mkdir -p "$2"
for c in stack::0/2 stack::1/2 both plain piece door:0/2 door:1/2; do
  name=${c//[:\/]/-}
  part=(${(s.:.)c}""); [[ $c == *::* ]] && part=($part[1] "" ${c##*:})
  CASE=${c%%:*} BIDS=${part[2]} CHANGES=${part[3]} WORKER_DIR=${1:A} OUT="$2/$name.jsonl" NAPKIN_ROOT=$root \
    python3 $root/tools/freecad_probe.py $here/thickness.py > "$2/$name.log" 2>&1 &
done
wait
grep -ahoE "CASE .*|[A-Za-z]*Error.*" "$2"/*.log | grep -v 3Dconnexion
