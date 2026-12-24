#!/bin/bash
# bash probes/H810-near-the-pointer/run.sh <snap|drag|faces>   (from the worktree root, through job.py run)
set -eu
dest=viewport/tests/quick/h810_$1.gd
test ! -e "$dest"
cp "probes/H810-near-the-pointer/$1.gd" "$dest"
old=viewport/tests/h810_old_selection_view.gd
git show 0777ebf0:viewport/selection_view.gd > "$old"
trap 'rm -f "$dest" "$dest.uid" "$old" "$old.uid"' EXIT
tools/quicktest.sh --section "h810_$1" 2>&1 | tee "scratch/h810_$1.txt" | cut -c1-600
log=$(sed -n "s/.*(logs: \(.*\)).*/\1/p" "scratch/h810_$1.txt"); grep -rhE "H810|SCRIPT ERROR|Parse Error|context " "$log" --include=*.log | cut -c1-500 | sort -u | head -60
