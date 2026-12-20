#!/bin/bash
# An isolated copy so exercising the real Mac dialog doesn't change either app's last model.
set -eu
cd "$(dirname "$0")/../.."
mkdir -p scratch
d=$(mktemp -d "$PWD/scratch/H653.XXXXXX")
cp -R viewport "$d/"
sed -i '' 's/config\/name="Napkin"/config\/name="Napkin H653"/' "$d/viewport/project.godot"
sed -i '' '/if ok and not paths.is_empty()/i\
		print("H653 callback ", ok, " ", paths, " filter ", _filter, " new ", new, " switch ", _switch_model)
' "$d/viewport/menus.gd"
sed -i '' '/^func switch_model/a\
	print("H653 switching ", path, " fresh ", fresh)
' "$d/viewport/model_files.gd"
if [ "${1:-}" = empty ]; then
  sed -i '' 's/var filters := PackedStringArray(\["\*\.FCStd ; FreeCAD model"\])/var filters := PackedStringArray()/' "$d/viewport/menus.gd"
fi
mkdir -p "$d/projects/Untitled/.napkin"
echo "$d"
SERVE_PORT=0 SERVE_PORT_FILE="$d/port" SERVE_IDLE_EXIT=10 \
  /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd -u "$d/user.cfg" -s "$d/system.cfg" \
  "$PWD/worker/replay.py" > "$d/worker.log" 2>&1 &
for i in {1..200}; do
  if [ -s "$d/port" ]; then break; fi
  sleep 0.1
done
port=$(cat "$d/port")
/Applications/Godot.app/Contents/MacOS/Godot --path "$d/viewport" --audio-driver Dummy --log-file "$d/engine.log" \
  -- --assembly --port="$port" --out="$d/out" --model="$d/projects/Untitled" -ApplePersistenceIgnoreState YES
