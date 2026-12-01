#!/bin/sh
cd "$(dirname "$0")"
for t in fix_b:1 fix_c:1 b50_b:10 b50_c:10 b200_a:40 b200_b:40 b200_c:40; do ./run.sh ${t#*:} ${t%%:*} >/dev/null; echo "$t done $(date +%T)"; done
