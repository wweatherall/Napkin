#!/bin/bash
# Opens Pips, the kitten game on top of Napkin, with sound (Napkin itself keeps sound off).
source "$(dirname "$0")/common.sh"
DIR="${TMPDIR:-/tmp}/pips"; mkdir -p "$DIR"
"$GD" --path viewport --audio-driver CoreAudio -- --pips --model="$DIR/pips.FCStd" --out="$DIR/out" \
  --freecad="$FC" --worker="$PWD/worker/replay.py" --worker-log="$DIR/worker.log"
