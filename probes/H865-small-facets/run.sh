#!/bin/bash
# bash probes/H865-small-facets/run.sh <shapes|door>   (from the worktree root, through job.py run)
set -eu
dest=viewport/tests/quick/h865_$1.gd
test ! -e "$dest"
cp "probes/H865-small-facets/$1.gd" "$dest"
trap 'rm -f "$dest" "$dest.uid"' EXIT
mkdir -p scratch
tools/quicktest.sh --viewport-only --section "h865_$1" > "scratch/h865_$1.txt" 2>&1 || true
tail -1 "scratch/h865_$1.txt"
log=$(sed -n "s/.*(logs: \(.*\)).*/\1/p" "scratch/h865_$1.txt")
grep -rhE "^PROBE|SCRIPT ERROR|Parse Error" "$log" | awk '!s[$0]++' | cut -c1-500
