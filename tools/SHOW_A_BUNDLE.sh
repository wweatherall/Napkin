#!/bin/bash
# Open a feedback bundle's ops in a test window at its camera, units and window size,
# writing a screenshot with the grid and one without (H679 / T453).
#   tools/SHOW_A_BUNDLE.sh "<bundle>" [--shots=<dir>] [--dir=<feedback_root>]
set -euo pipefail

cd "$(dirname "$0")/.."
GD="${GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}"
FEEDBACK_DIR="${HOME}/Documents/Napkin/Feedback"
SHOTS_DIR=""
TARGET=""

while [ $# -gt 0 ]; do
  case "$1" in
    --shots=*) SHOTS_DIR="${1#--shots=}" ;;
    --shots) shift; SHOTS_DIR="${1:-}" ;;
    --dir=*) FEEDBACK_DIR="${1#--dir=}" ;;
    --dir) shift; FEEDBACK_DIR="${1:-}" ;;
    -h|--help)
      echo 'Usage: tools/SHOW_A_BUNDLE.sh "<bundle>" [--shots=<dir>] [--dir=<feedback_root>]'
      exit 0
      ;;
    *) TARGET="$1" ;;
  esac
  shift
done

if [ -z "$TARGET" ]; then
  echo 'Usage: tools/SHOW_A_BUNDLE.sh "<bundle>" [--shots=<dir>] [--dir=<feedback_root>]' >&2
  exit 1
fi

BUNDLE=$(python3 - "$FEEDBACK_DIR" "$TARGET" <<'PY'
import sys
from pathlib import Path

root, target = Path(sys.argv[1]), sys.argv[2]
if target in ("--latest", "latest"):
    if not root.is_dir():
        sys.exit(f"Feedback directory not found: {root}")
    dirs = sorted(
        (p for p in root.iterdir() if p.is_dir() and (p / "ops.json").is_file()),
        key=lambda p: p.name,
        reverse=True,
    )
    if not dirs:
        sys.exit(f"No feedback bundles with ops.json in {root}")
    print(dirs[0])
else:
    p = Path(target)
    if p.is_dir():
        print(p.resolve())
    elif (root / target).is_dir():
        print((root / target).resolve())
    else:
        sys.exit(f"Feedback bundle not found: {target}")
PY
)

if [ ! -f "$BUNDLE/ops.json" ]; then
  echo "Missing ops.json in $BUNDLE" >&2
  exit 1
fi

OUT=$(mktemp -d "${TMPDIR:-/tmp}/napkin-show-bundle-XXXXXX")
if [ -z "$SHOTS_DIR" ]; then
  SHOTS_DIR="$OUT/shots"
fi
mkdir -p "$OUT/out" "$SHOTS_DIR"

SECTION="_show_bundle_$$"
SECTION_FILE="viewport/tests/quick/${SECTION}.gd"
cleanup() {
  rm -f "$SECTION_FILE" "${SECTION_FILE}.uid"
}
trap cleanup EXIT

cat > "$SECTION_FILE" <<'GDSCRIPT'
extends RefCounted
const Main := preload("res://main.gd")
const Harness := preload("res://tests/harness.gd")
const Geo := preload("res://tool_geometry.gd")
var harness: Harness
var m: Main:
	get: return harness.m

func run() -> void:
	var bundle := OS.get_environment("NAPKIN_SHOW_BUNDLE")
	var ops_raw = JSON.parse_string(FileAccess.get_file_as_string(bundle.path_join("ops.json")))
	var ops: Array = ops_raw["ops"] if ops_raw is Dictionary else (ops_raw if ops_raw is Array else [])
	await harness._fresh("show_bundle", ops)

	var st_path := bundle.path_join("state.json")
	if FileAccess.file_exists(st_path):
		var st_raw = JSON.parse_string(FileAccess.get_file_as_string(st_path))
		if st_raw is Dictionary:
			var units := str(st_raw.get("units", ""))
			if not units.is_empty():
				m.set_units(units)
			var ws = st_raw.get("window_size", [])
			if ws is Array and ws.size() == 2 and int(ws[0]) > 0 and int(ws[1]) > 0:
				DisplayServer.window_set_size(Vector2i(int(ws[0]), int(ws[1])))
				await harness._frames(4)
			var cam = st_raw.get("camera", {})
			if cam is Dictionary and cam.has("target") and cam["target"] is Array and cam["target"].size() == 3:
				var t: Array = cam["target"]
				var tg: Vector3 = Geo.g2m(Vector3(float(t[0]), float(t[1]), float(t[2])))
				await harness._view(tg, float(cam.get("yaw_deg", 0.0)), float(cam.get("pitch_deg", 0.0)), float(cam.get("dist", 2.0)))

	await harness._frames(10)
	await harness._shot("bundle_with_grid")
	var grid: Node3D = m.get_node_or_null("Grid")
	if grid != null:
		grid.visible = false
	await harness._frames(4)
	await harness._shot("bundle_no_grid")
	if grid != null:
		grid.visible = true
	harness._ok("show bundle screenshots captured", true, bundle)
GDSCRIPT

NAPKIN_SHOW_BUNDLE="$BUNDLE" "$GD" --path viewport --audio-driver Dummy --position 1000,600 \
  --log-file "$OUT/engine.log" -- \
  --quicktest --section="$SECTION" --out="$OUT/out" --shots="$SHOTS_DIR" --worker-log="$OUT/worker.log" \
  -ApplePersistenceIgnoreState YES > "$OUT/godot.log" 2>&1

echo "Bundle: $BUNDLE"
echo "With grid: $SHOTS_DIR/bundle_with_grid.png"
echo "No grid:   $SHOTS_DIR/bundle_no_grid.png"
echo "Logs:      $OUT"
