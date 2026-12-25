#!/bin/bash
# Builds dist/web: Napkin as a page (docs/web-preview.md), ready to copy to a website folder.
#   tools/BUILD_THE_WEB_PAGE.sh [folder with FreeCAD's worker.js and its files] [link to that FreeCAD's source]
# Needs Godot's web template, once: web_nothreads_release.zip from Godot's export templates, in
# ~/Library/Application Support/Godot/export_templates/<version>/.
set -euo pipefail
cd "$(dirname "$0")/.."
FREECAD="${1:-}"; SOURCE="${2:-}"
GODOT="${GODOT:-/Applications/Godot.app/Contents/MacOS/Godot}"
OUT=dist/web
rm -rf "$OUT"; mkdir -p "$OUT/resources/materials"
"$GODOT" --headless --path viewport --import > /dev/null 2>&1 || true
LOG=$("$GODOT" --headless --path viewport --export-release Web "$PWD/$OUT/index.html" 2>&1) || true
[ -f "$OUT/index.wasm" ] || { echo "$LOG" | grep -iE "error|template" | head; echo "The page wasn't built."; exit 1; }
cp web/napkin_worker.js web/about.html viewport/fonts/LICENSE_DEJAVU.txt "$OUT/"
cp -R materials/textures "$OUT/resources/materials/"
cp viewport/preferences.gd "$OUT/resources/"
if [ -n "$FREECAD" ]; then cp -R "$FREECAD" "$OUT/freecad"; fi
python3 - "$OUT" "$SOURCE" <<'PY'
import gzip, html, json, os, sys
out, source = sys.argv[1:]
res = os.path.join(out, "resources")
files = {os.path.relpath(os.path.join(d, f), res): os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(res) for f in sorted(fs) if not f.startswith(".")}
def put(name, old, new):
    path = os.path.join(out, name); text = open(path).read(); assert text.count(old) == 1, old
    open(path, "w").write(text.replace(old, new))
put("index.html", "{/*FILES*/}", json.dumps(files))
put("about.html", "<!--FREECAD_SOURCE-->", f'<a href="{html.escape(source)}">The source of this build</a>.' if source else "")
raw = zipped = 0
for d, _, fs in os.walk(out):
    for f in fs:
        data = open(os.path.join(d, f), "rb").read(); small = len(gzip.compress(data, 9)); raw += len(data); zipped += small
        if len(data) > 1e6: print(f"{os.path.relpath(os.path.join(d, f), out):28} {len(data)/1e6:6.1f} MB, {small/1e6:5.1f} gzipped")
        if len(data) > 100e6: print("  TOO BIG for GitHub Pages: 100 MB a file")
print(f"{out}: {raw/1e6:.1f} MB, {zipped/1e6:.1f} gzipped" + ("" if os.path.exists(os.path.join(out, "freecad")) else ". No FreeCAD in it"))
PY
