#!/bin/sh
# all.sh: two runs of 8 on today's worker (H262's PROBE_FIX runs went with H265), then one run with the inner timers off
cd "$(dirname "$0")"
for r in a b; do python3 client.py now_$r 8; done
PROBE_OFF=1 python3 client.py now_off 4 nothing,hide,push_plain
