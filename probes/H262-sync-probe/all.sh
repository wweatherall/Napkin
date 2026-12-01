#!/bin/sh
# all.sh: two runs each, alternating, with and without the fixes, then one run with the inner timers off
cd "$(dirname "$0")"
for r in a b; do
  PROBE_FIX=0 python3 client.py base_$r 8
  PROBE_FIX=1 python3 client.py fix_$r 8
done
PROBE_OFF=1 PROBE_FIX=0 python3 client.py off 4 nothing,hide,push_plain
