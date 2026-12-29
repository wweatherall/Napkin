#!/bin/bash
# Builds dist/web: Napkin as a page (docs/web-preview.md), ready to copy to a website folder. With FreeCAD, dist/web/tutorial/
# is Pips, the kitten game, which uses the engine and FreeCAD beside it.
#   tools/BUILD_THE_WEB_PAGE.sh [folder with FreeCAD's worker.js and its files]
# Without a FreeCAD folder, builds only Godot's page with plain worker/*.py (for layout checks or probes/web-preview/bridge.mjs).
# With a FreeCAD folder, also needs Node on PATH to compile FreeCAD's Python and build ready.marshal (web/lean/pack_freecad.cjs).
# That folder's SOURCE.txt holds the link to the FreeCAD source it was built from, for the licences page.
# Needs Godot's web template, once: web_nothreads_release.zip from Godot's export templates, in
# ~/Library/Application Support/Godot/export_templates/<version>/ (macOS) or
# ~/.local/share/godot/export_templates/<version>/ (Linux).
set -euo pipefail
cd "$(dirname "$0")/.."
FREECAD="${1:-}"; SOURCE=""
if [ -n "$FREECAD" ]; then
  [ -f "$FREECAD/worker.js" ] || { echo "FreeCAD folder '$FREECAD' has no worker.js."; exit 1; }
  command -v node >/dev/null 2>&1 || { echo "Need node on PATH to compile FreeCAD's Python and build ready.marshal (install Node, or run without a FreeCAD folder for a Godot-only page)."; exit 1; }
  [ -f "$FREECAD/SOURCE.txt" ] && SOURCE=$(head -1 "$FREECAD/SOURCE.txt")
fi
if [ -z "${GODOT:-}" ]; then
  . tools/find_programs.sh
  GODOT="$GD"
fi
OUT=dist/web
rm -rf "$OUT"; mkdir -p "$OUT/resources/materials"
"$GODOT" --headless --path viewport --import > /dev/null 2>&1 || true
LOG=$("$GODOT" --headless --path viewport --export-release Web "$PWD/$OUT/index.html" 2>&1) || true
[ -f "$OUT/index.wasm" ] || { echo "$LOG" | grep -iE "error|template" | head; echo "The page wasn't built."; exit 1; }
cp web/napkin_worker.js web/about.html viewport/fonts/LICENSE_DEJAVU.txt "$OUT/"
cp -R materials/textures "$OUT/resources/materials/"
cp viewport/preferences.gd "$OUT/resources/"
mkdir "$OUT/worker"        # Napkin's own side of FreeCAD: the page's worker.js loads it, so it changes without a FreeCAD build
for f in worker/*.py; do case "$f" in worker/test_*) ;; *) cp "$f" "$OUT/worker/" ;; esac; done
echo "${VERSION:-$(git rev-parse HEAD 2>/dev/null || echo unknown)}" > "$OUT/version.txt"
if [ -n "$FREECAD" ]; then
  cp -R "$FREECAD" "$OUT/freecad"; cp web/freecad_start.js "$OUT/freecad/start.js"
  # Safari's wasm compiler breaks CPython's compile() on a type note inside a module-level `if` ("compile returned NULL"): FreeCAD
  # couldn't start. Python's library has one, under `if False:`; it becomes a comment (same length: the files are packed by offset).
  LC_ALL=C sed -i.bak 's/^    _theme: Theme$/    #theme: Theme/' "$OUT/freecad/python.data" && rm "$OUT/freecad/python.data.bak"
fi
python3 - "$OUT" "$SOURCE" <<'PY'
import html, json, os, sys
out, source = sys.argv[1:]
res = os.path.join(out, "resources")
files = {os.path.relpath(os.path.join(d, f), res): os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(res) for f in sorted(fs) if not f.startswith(".")}
def put(name, old, new):
    path = os.path.join(out, name); text = open(path).read(); assert text.count(old) == 1, old
    open(path, "w").write(text.replace(old, new))
json.dump(sorted(os.listdir(os.path.join(out, "worker"))), open(os.path.join(out, "worker/files.json"), "w"))
put("index.html", "{/*FILES*/}", json.dumps(files))
put("about.html", "<!--FREECAD_SOURCE-->", f'<a href="{html.escape(source)}">The source of this build</a>.' if source else "")
# Godot's loader tees the .wasm download through response.clone(), holding a second copy until unload; nothing reads the original again.
put("index.js", "new Response(response.clone().body,", "new Response(response.body,")
# Each audio chunk posted a subarray view, so structured clone copied the whole ring buffer behind it instead of just the chunk.
put("index.js", 'port.postMessage({cmd:"chunk",data:wbuf.subarray(0,tot_sent)})', 'port.postMessage({cmd:"chunk",data:wbuf.slice(0,tot_sent)})')
PY
if [ -n "$FREECAD" ]; then
  # Compile FreeCAD/stdlib + Napkin worker Python with this FreeCAD's own Python and make op_contracts.ready_made() (T656).
  # Runs after the _theme patch above and before MAKE_THE_TUTORIAL_FOLDER.py so the tutorial copies the compiled worker pack.
  node web/lean/pack_freecad.cjs --compiled-only "$OUT"
  GAME="$PWD/dist/tutorial.pck"
  LOG=$("$GODOT" --headless --path viewport --export-pack Tutorial "$GAME" 2>&1) || true
  [ -f "$GAME" ] || { echo "$LOG" | grep -iE "error" | head; echo "The tutorial wasn't built."; exit 1; }
  python3 tools/MAKE_THE_TUTORIAL_FOLDER.py "$OUT" "$GAME" "$OUT/tutorial"; rm "$GAME"
fi
python3 - "$OUT" <<'PY'
import gzip, os, sys
out = sys.argv[1]
raw = zipped = 0
for d, _, fs in os.walk(out):
    for f in fs:
        data = open(os.path.join(d, f), "rb").read(); small = len(gzip.compress(data, 9)); raw += len(data); zipped += small
        if len(data) > 1e6: print(f"{os.path.relpath(os.path.join(d, f), out):28} {len(data)/1e6:6.1f} MB, {small/1e6:5.1f} gzipped")
        if len(data) > 100e6: print("  TOO BIG for GitHub Pages: 100 MB a file")
print(f"{out}: {raw/1e6:.1f} MB, {zipped/1e6:.1f} gzipped" + ("" if os.path.exists(os.path.join(out, "freecad")) else ". No FreeCAD in it"))
PY
