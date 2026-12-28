#!/bin/bash
# bash probes/H870-hover-freeze/run.sh   (from the worktree root, through job.py run)
set -eu
dest=viewport/tests/quick/h870_hover.gd
test ! -e "$dest"
cp probes/H870-hover-freeze/hover.gd "$dest"
trap 'rm -f "$dest" "$dest.uid"' EXIT
tools/quicktest.sh --section h870_hover 2>&1 | tee scratch/h870.txt | cut -c1-600
log=$(sed -n "s/.*(logs: \(.*\)).*/\1/p" scratch/h870.txt); grep -rhE "H870|SCRIPT ERROR|Parse Error" "$log" --include=*.log | cut -c1-600 | sort -u | head -30
