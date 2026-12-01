#!/bin/sh
# run.sh <name> [godot args]: one probe run on a fresh copy of the 200-board model
here=$(cd "$(dirname "$0")" && pwd); d=$here/run/$1; shift
rm -rf "$d"; mkdir -p "$d"; cp "$here/source.FCStd" "$d/model.FCStd"
echo "LOAD before $(sysctl -n vm.loadavg)"
/Applications/Godot.app/Contents/MacOS/Godot --path "$here/viewport" "$@" -- --frametest --model="$d/model.FCStd" --out="$d" --worker-log="$d/worker.log" --shots="$d" 2>&1
echo "LOAD after $(sysctl -n vm.loadavg)"
