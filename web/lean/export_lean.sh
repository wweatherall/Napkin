#!/bin/bash
# export_lean.sh <lean Godot's template zip> <out folder> [--tests]: viewport/ as a web export for the tutorial in less memory.
# Works on a copy, so nothing here changes the desktop app or the /napkin/ page: smaller drawing buffers, and the kittens'
# coats stored as a photo is (lossy, quality 0.9) in place of exactly. --tests keeps viewport/tests in, for record_used.mjs.
set -euo pipefail
TEMPLATE=$(realpath "$1"); mkdir -p "$2"; OUT=$(realpath "$2"); TESTS="${3:-}"
ROOT=$(cd "$(dirname "$0")/../.." && pwd); GODOT="${GODOT:-godot}"; V=$(mktemp -d)/viewport
trap 'rm -rf "$(dirname "$V")"' EXIT
cp -r "$ROOT/viewport" "$V"
sed -i.bak "/^\[preset.2.options\]/a\\
custom_template/release=\"$TEMPLATE\"
" "$V/export_presets.cfg"
# item_buffer_size: how many pieces of interface one buffer holds; Godot keeps about ten such buffers, 2 MB each, and one more in its own memory
sed -i.bak '/^anti_aliasing\/quality\/msaa_3d/a\
gl_compatibility/item_buffer_size=2048\
limits/global_shader_variables/buffer_size=1024
' "$V/project.godot"
for f in "$V"/pips/kittens/coats/*.png.import; do sed -i.bak 's/^compress\/mode=0/compress\/mode=1/; s/^compress\/lossy_quality=.*/compress\/lossy_quality=0.9/' "$f"; done
rm -f "$V"/.godot/imported/*tabby* "$V"/.godot/imported/{tortoiseshell,siamese,black,white}.png*
if [ "$TESTS" = --tests ]; then
  sed -i.bak 's/exclude_filter="test_[^"]*"/exclude_filter=""/' "$V/export_presets.cfg"
  # in a page the suite's settings come from the address: ?args=--pipstest&PIPS_MOVES_ONLY=1
  sed -i.bak 's/OS\.get_environment(\("PIPS_[A-Z_]*"\))/str(JavaScriptBridge.eval("new URLSearchParams(location.search).get(\x27" + \1 + "\x27) || \x27\x27"))/g' "$V/tests/suites/pips.gd"
  sed -i.bak 's/PIPS ? \["--pips"\] : \[\])/PIPS ? ["--pips"] : [], (new URLSearchParams(location.search).get("args") || "").split(" ").filter(Boolean))/' "$V/page.html"
fi
find "$V" -name '*.bak' -delete
"$GODOT" --headless --path "$V" --import > /dev/null 2>&1 || true
"$GODOT" --headless --path "$V" --export-release Tutorial "$OUT/index.html" 2>&1 | grep -E "ERROR|SCRIPT" | grep -v 'preset.0' || true
ls -l "$OUT" | awk '{print $5, $9}' | grep -E "wasm|pck"
