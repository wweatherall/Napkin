#!/bin/sh
cd "$(dirname "$0")"
for n in 1 2 3; do ./run.sh cold$n > cold$n.txt 2>&1; done
echo ALL DONE
