#!/bin/bash
# export_lean.sh <lean Godot's template zip> <out folder> [--tests]: viewport/ as a web export for the tutorial in less memory.
# Works on a copy, so nothing here changes the desktop app or the /napkin/ page. --tests keeps viewport/tests in, for record_used.mjs.
set -euo pipefail
TEMPLATE=$(realpath "$1"); mkdir -p "$2"; OUT=$(realpath "$2"); TESTS="${3:-}"
ROOT=$(cd "$(dirname "$0")/../.." && pwd); GODOT="${GODOT:-godot}"; V=$(mktemp -d)/viewport
trap 'rm -rf "$(dirname "$V")"' EXIT
cp -r "$ROOT/viewport" "$V"
sed -i.bak "/^\[preset.1.options\]/a\\
custom_template/release=\"$TEMPLATE\"
" "$V/export_presets.cfg"
if [ "$TESTS" = --tests ]; then
  sed -i.bak 's/exclude_filter="test_[^"]*"/exclude_filter=""/' "$V/export_presets.cfg"
  # in a page the suite's settings come from the address: ?args=--pipstest&PIPS_MOVES_ONLY=1
  sed -i.bak 's/OS\.get_environment(\("PIPS_[A-Z_]*"\))/str(JavaScriptBridge.eval("new URLSearchParams(location.search).get(\x27" + \1 + "\x27) || \x27\x27"))/g' "$V/tests/suites/pips.gd"
  sed -i.bak 's/PIPS ? \["--pips"\] : \[\])/PIPS ? ["--pips"] : [], (new URLSearchParams(location.search).get("args") || "").split(" ").filter(Boolean))/' "$V/page.html"
fi
find "$V" -name '*.bak' -delete
"$GODOT" --headless --path "$V" --import > /dev/null 2>&1 || true
"$GODOT" --headless --path "$V" --export-release Web "$OUT/index.html" 2>&1 | grep -E "ERROR|SCRIPT" | grep -v 'preset.0' || true
ls -l "$OUT" | awk '{print $5, $9}' | grep -E "wasm|pck"
