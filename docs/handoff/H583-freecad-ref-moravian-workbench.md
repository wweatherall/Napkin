### H583 — FreeCAD reference model: Moravian Workbench

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: answered | For: large
Kind: research
References: G14, William 2026-12-14.
Touches: probes/freecad-models/moravian-workbench/build.py (new), probes/freecad-models/moravian-workbench/moravian-workbench.FCStd (new), probes/freecad-models/moravian-workbench/preview.png (new), probes/freecad-models/moravian-workbench/notes.md (new)

Today:
William wants idiomatic FreeCAD 1.1.4 reference models of his real woodworking projects before building them in Napkin, using FreeCAD best practices (master/skeleton sketches, `App::VarSet` or `Spreadsheet`, `PartDesign`, `Assembly`, `Draft`, `Part`, `BIM`, etc. — whatever fits best).
Source file: `/Users/Will/Documents/SketchUp/Moravian Workbench.skp` (60 component instances, 21 defs, 14 rotated/angled, 10 mirrored, nesting depth 3: `Leg`×8, `Short Bottom/Top Stretcher`×4, `Front Stretcher`×2, `Mid Short`×4, `tusk wedge`×4, `Leg Assembly`×4, `Top`×2, `Tool Tray`×2, `Backer`×2, `Leg Vise`×3 with `Chop`, `Screw`, `Handle`). Note: the `.skp` may contain multiple copies/views of the bench (e.g. assembled + exploded or front/back); inspect `dump_source.py` and build one clean assembled Moravian Workbench.
FreeCAD 1.1.4 is installed at `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd` with `Assembly`, `BIM`, `Draft`, `Part`, `PartDesign`, `Sketcher`, `Spreadsheet`, `TechDraw`.

Reading path:
1. `probes/freecad-models/dump_source.py` — run `python3 probes/freecad-models/dump_source.py "/Users/Will/Documents/SketchUp/Moravian Workbench.skp"` to inspect exact component definitions, local sizes, and world placements.
2. `tools/freecad_probe.py` — for rendering a GUI screenshot (`--gui`) of the resulting `.FCStd`.

Request:
1. Inspect `/Users/Will/Documents/SketchUp/Moravian Workbench.skp` using `dump_source.py` (and a quick local SketchUpAPI query if you need exact leg splay angles or tusk-tenon geometry).
2. Write `probes/freecad-models/moravian-workbench/build.py` to build a clean, parametric FreeCAD model (`probes/freecad-models/moravian-workbench/moravian-workbench.FCStd`) of the Moravian Workbench.
   - Use FreeCAD best practices: master side/front skeleton `Sketcher` sketches driving leg splay angle, bench height, width, length, and stretcher positions + `App::VarSet` or `Spreadsheet`; `PartDesign::Body` for unique parts (including splayed legs, wedged through-tenon stretchers, tusk wedges, top, tool tray, leg vise chop/screw/handle — simplify screw threads to a clean cylinder/rod); use FreeCAD 1.1's `Assembly` workbench (or `App::Part` + `App::Link` / `Assembly::AssemblyObject` with joints) for the `Leg Assembly` and `Leg Vise` sub-assemblies where appropriate.
   - Verify every solid is valid (`isValid()`) and `doc.recompute()` finishes with zero errors.
   - Verify parametricity: tweak a driving parameter (e.g. bench length or height), recompute, confirm stretchers/top/legs update cleanly, then save at nominal dimensions.
3. Render `probes/freecad-models/moravian-workbench/preview.png` showing the finished FreeCAD model.
4. Write `probes/freecad-models/moravian-workbench/notes.md` summarizing the workbenches/patterns used (including how `Assembly` worked for sub-assemblies/vise), how the master sketches/parameters drive the angled joinery, and what Napkin would need to produce a similar tree (G14).

Checks: Run `build.py` in `freecadcmd`, confirm `moravian-workbench.FCStd` opens and recomputes with zero errors, `preview.png` is non-empty, and `tools/TEST_YOUR_CODE_FAST.sh` passes.

Response (gemini-birch-1214-222055):
- Branch: `gemini/h583-freecad-ref-moravian-workbench` (commit `bd95ea34` + this handoff update).
- Inspected `/Users/Will/Documents/SketchUp/Moravian Workbench.skp` via `dump_source.py` and SketchUp C API vertex inspection (88" x 24" x 36" bench, 15-degree splayed legs, wedged through-tenon stretchers, and leg vise).
- Created `probes/freecad-models/moravian-workbench/build.py` generating `moravian-workbench.FCStd` (212 objects, 13 valid `PartDesign::Body` solids: `App::VarSet` `Parameters`, `MasterSideSkeleton` & `MasterEndSkeleton`, `Assembly::AssemblyObject` `LegAssembly_Left` & `LegVise` with `JointGroup` `GroundedJoint`s, 180-deg rotated `App::Link` `LegAssembly_Right`, and 4x `App::Link` `TuskWedges`).
- Verified parametricity (`BenchLength` +300 mm, `BenchHeight` +50 mm) and reopen recompute (`recompute=0`, 0 invalid objects).
- Rendered `probes/freecad-models/moravian-workbench/preview.png` via `tools/freecad_probe.py --gui` and wrote `probes/freecad-models/moravian-workbench/notes.md`.
- Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (all 16 tools feature suites; viewport skipped for tools-only scope).
