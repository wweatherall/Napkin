#!/bin/bash
# bash probes/H814-crossing-fillets-rotate/run.sh   (from the worktree root, through job.py run)
set -eu
dest=viewport/tests/quick/h814_bench.gd
test ! -e "$dest"
cp "probes/H814-crossing-fillets-rotate/bench.gd" "$dest"
git show adbd09b0:viewport/regions.gd > viewport/tests/h814_old_regions.gd
git show adbd09b0:viewport/tools/fillet_tool.gd > viewport/tests/h814_old_fillet_tool.gd
git show adbd09b0:viewport/tools/rotate_tool.gd > viewport/tests/h814_old_rotate_tool.gd
trap 'rm -f "$dest" "$dest.uid" viewport/tests/h814_old_regions.gd viewport/tests/h814_old_regions.gd.uid viewport/tests/h814_old_fillet_tool.gd viewport/tests/h814_old_fillet_tool.gd.uid viewport/tests/h814_old_rotate_tool.gd viewport/tests/h814_old_rotate_tool.gd.uid' EXIT
mkdir -p scratch
tools/quicktest.sh --section "h814_bench" 2>&1 | tee "scratch/h814_bench.txt" | cut -c1-600
log=$(sed -n "s/.*(logs: \(.*\)).*/\1/p" "scratch/h814_bench.txt")
grep -rhE "H814|FAIL|SCRIPT ERROR|Parse Error" "$log" --include=*.log | cut -c1-500 | sort -u
