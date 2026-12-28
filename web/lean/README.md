# The tutorial in less memory

Makes a self-contained folder for `napkin/tutorial/` that uses far less memory than the page made from `dist/web`. The desktop
app and the `/napkin/` page aren't made here and don't change. What each part does and saves: `docs/web-preview.md`, section 7.

    web/lean/build_wasmcold.sh ~/lean          # once: the splitter
    web/lean/build_godot.sh ~/lean             # once, and after a change to the patch or the class list
    Z=~/lean/godot/bin/godot.web.template_release.wasm32.nothreads.zip
    web/lean/export_lean.sh $Z ~/lean/export
    web/lean/make_lean_tutorial.py ~/lean/export <FreeCAD's web build> <out folder> --split web/lean/used --wasmcold ~/lean/wasmcold

`used/*.bin` says which functions the game uses. It belongs to one build of each engine: after building Godot again or taking a new FreeCAD, record it
again. A stale list doesn't break the game (a missing function is fetched when it's first called), it only makes it stutter and
grow, and `wasmcold` refuses a list longer than the program.

    web/lean/export_lean.sh $Z ~/lean/export-tests --tests
    web/lean/make_lean_tutorial.py ~/lean/export-tests <FreeCAD> ~/lean/count --count --wasmcold ~/lean/wasmcold
    # serve it, then, each one alone or two at a time (the suites are timed):
    web/lean/record_used.mjs http://127.0.0.1:8110/ tools suite "PIPS_MOVES_ONLY=no&PIPS_TOOLS_ONLY=1"
    web/lean/record_used.mjs http://127.0.0.1:8110/ moves suite "PIPS_MOVES_ONLY=1"
    web/lean/record_used.mjs http://127.0.0.1:8110/ crowds suite "PIPS_MOVES_ONLY=crowds"
    web/lean/record_used.mjs http://127.0.0.1:8110/ desk desk
    web/lean/record_used.mjs http://127.0.0.1:8110/ phone phone
    web/lean/merge_used.py

Measure with `measure.mjs <address> <name>` (what it counts is written at its top), or run
`node tools/MEASURE_THE_START.mjs` for `/napkin/`, `/napkin/tutorial/` and the desktop app together. `tab.mjs` finds
Chrome or Chromium on macOS and Linux (including `@sparticuz/chromium` on the cloud computer).

Leaving a cut out: without `--split` both programs stay whole (no `wasmcold` needed); Godot's own template zip in place of `$Z`
gives the full Godot; the rest are lines of their own in `lean.js` and `export_lean.sh`.

The levels, run by desktop Godot against this folder's own FreeCAD:

    web/lean/bridge.cjs 7711 <out folder> &
    PIPS_MOVES_ONLY=no godot --path viewport -- --pips --pipstest --port=7711 --shots=<folder>
