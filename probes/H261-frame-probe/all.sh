#!/bin/sh
cd "$(dirname "$0")"
for n in 1 2 3; do ./run.sh cold$n > cold$n.txt 2>&1; done
for n in 1 2 3; do FRAME_WARM=1 ./run.sh hot$n > hot$n.txt 2>&1; done
for n in 1 2 3; do FRAME_ONEPUSH=1 ./run.sh one$n > one$n.txt 2>&1; done
echo ALL DONE
