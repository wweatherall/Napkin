#!/bin/bash
# Loads every viewport script once, headless, and prints any parse error. Exit 1 if there is one.
# The test scripts run this first: a script that doesn't parse leaves Godot sitting with no test running.
# Batched by default: one Godot loads every script (H758: 23.6 -> 5.6 s wall, 123 -> 4.7 s CPU across 177 scripts).
# --per-script runs one Godot per script in parallel.
cd "$(dirname "$0")/.."
. tools/gate.sh || exit 1
set_test_tmpdir || exit 1
if [ -f tools/find_programs.sh ]; then . tools/find_programs.sh
else FC=${NAPKIN_FREECAD:-/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd}; GD=${NAPKIN_GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}; fi   # a copy without it
OUT=$(make_test_output parse) || exit 1
# Keep engine logs in this run's output folder, away from the app's rotating log.
mkdir "$OUT/engine" || exit 1
# A fresh checkout has none of Godot's imports, so a script that preloads a model or picture can't load (H925: the merge's
# clean copy, on kitten.glb). About 11 s, once per checkout.
if [ ! -d viewport/.godot/imported ] && [ -n "$(find viewport -name '*.import' -print -quit)" ]; then
  echo "parse: importing the models and pictures"
  "$GD" --headless --path viewport --import > "$OUT/engine/import.log" 2>&1 || echo "parse: the import ended badly: $OUT/engine/import.log"
fi
BATCHED=1
case "${1:-}" in
  --per-script) BATCHED=0 ;;
  --batched|"") BATCHED=1 ;;
esac
i=0
shopt -s nullglob
SCRIPTS=(viewport/*.gd viewport/tools/*.gd viewport/tests/*.gd viewport/tests/quick/*.gd viewport/tests/suites/*.gd)
# drive.py stages this one script only until the window answers. It can disappear
# between globbing and ResourceLoader.load (H874), in either parse mode.
for index in "${!SCRIPTS[@]}"; do
  if [ "${SCRIPTS[$index]}" = viewport/tests/suites/drive.gd ]; then
    echo "parse: skipping the drive window's temporary suite"
    unset 'SCRIPTS[index]'
  fi
done
check_batched() {
  local dir="$OUT/batch" f
  local paths=()
  mkdir "$dir" || return 2
  for f in "$@"; do paths+=("${f#viewport/}"); done
  cat > "$dir/check.gd" <<'GD'
extends SceneTree

func _initialize() -> void:
	for path in OS.get_cmdline_user_args():
		print("NAPKIN_PARSE_FILE ", path)
		var script := ResourceLoader.load("res://" + path) as GDScript
		# The loader can return an invalid script, including one already loaded as a dependency.
		if script == null or (not script.can_instantiate() and not script.is_abstract()):
			printerr("SCRIPT ERROR: Could not compile ", path)
	print("NAPKIN_PARSE_COMPLETE")
	quit()
GD
  if ! "$GD" --headless --path viewport --log-file "$dir/engine.log" --script "$dir/check.gd" -- "${paths[@]}" > "$dir/log" 2>&1 ||
     ! grep -qx 'NAPKIN_PARSE_COMPLETE' "$dir/log"; then
    cat "$dir/log" >&2
    return 2
  fi
  awk '
    /^NAPKIN_PARSE_FILE / { file = substr($0, length("NAPKIN_PARSE_FILE ") + 1); errors = 0; next }
    /ERROR|Parse Error|Compile Error/ && file != "" && errors < 3 {
      if (errors++ == 0) printf "PARSE viewport/%s:\n", file
      print
      place = 1
      next
    }
    place && /^[ \t]+at: / { print }      # the line number
    { place = 0 }
  ' "$dir/log" > "$OUT/$i" || return 2
  if [ ! -s "$OUT/$i" ]; then rm "$OUT/$i"; fi
}
if [ "$BATCHED" -eq 1 ]; then
  if ! check_batched "${SCRIPTS[@]}"; then rm -rf "$OUT"; exit 2; fi
  i=$((i + 1))
else
  for f in "${SCRIPTS[@]}"; do
    # Any ERROR line counts, not only "SCRIPT ERROR|Parse Error": a clean check prints none, and H285 lost a
    # compile error that had other wording. A nonzero exit counts too.
    ( LOG=$("$GD" --headless --path viewport --log-file "$OUT/engine/$i.log" --check-only --script "res://${f#viewport/}" 2>&1); CODE=$?
      ERR=$(printf '%s\n' "$LOG" | grep -E "ERROR|Parse Error|Compile Error" | head -3)
      [ -z "$ERR" ] && [ "$CODE" -ne 0 ] && ERR="Godot exited $CODE: $(printf '%s\n' "$LOG" | tail -3)"
      [ -n "$ERR" ] && printf 'PARSE %s:\n%s\n' "$f" "$ERR" > "$OUT/$i" ) &
    i=$((i + 1))
  done
fi
wait
BAD=0
if [ -f tools/check_actions.py ]; then python3 -B tools/check_actions.py || BAD=1; fi
for e in "$OUT"/*; do [ -f "$e" ] && { cat "$e"; BAD=1; }; done
rm -rf "$OUT"
python3 - <<'PY' || BAD=1
import glob, re, sys
from pathlib import Path

harness = Path("viewport/tests/harness.gd")
if not harness.is_file():
    sys.exit(0)
harness_text = harness.read_text(encoding="utf-8")
funcs = set(re.findall(r"^func\s+(_\w+)\s*\(", harness_text, re.M))
missing = []
for pattern in ("viewport/tests/quick/*.gd", "viewport/tests/suites/*.gd"):
    for path in sorted(glob.glob(pattern)):
        for lineno, line in enumerate(Path(path).read_text(encoding="utf-8").splitlines(), 1):
            code = line.split("#", 1)[0]
            for m in re.finditer(r"\bharness\.(_\w+)\s*\(", code):
                name = m.group(1)
                if name not in funcs:
                    missing.append((path, lineno, name))
for path, lineno, name in missing:
    print(f"HARNESS {path}:{lineno}: missing func {name} in viewport/tests/harness.gd")
sys.exit(1 if missing else 0)
PY
exit $BAD
