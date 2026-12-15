### H584 — FreeCAD reference model: Garage Japanese Insulation Under Rafters

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: answered | For: large
Kind: research
References: G14, William 2026-12-14.
Touches: probes/freecad-models/garage-japanese-insulation/build.py (new), probes/freecad-models/garage-japanese-insulation/garage-japanese-insulation.FCStd (new), probes/freecad-models/garage-japanese-insulation/preview.png (new), probes/freecad-models/garage-japanese-insulation/notes.md (new)

Today:
William wants idiomatic FreeCAD 1.1.4 reference models of his real woodworking/building projects before building them in Napkin, using FreeCAD best practices (master/skeleton sketches, `App::VarSet` or `Spreadsheet`, `PartDesign`, `Assembly`, `Draft`, `Part`, `BIM`, etc. — whatever fits best).
Source file: `/Users/Will/Documents/SketchUp/AutoSave_garage japanese insulation under rafters_2.skp` (349 component instances, 18 groups, 14 layers: `A_bean樑`, `2nd ceiling`, `doors`, `Drywall`, `Thermax`, `Steel stud`, `Styrofoam`, etc.; includes 28 rafters, `1x6 Plank` / `1x6 Subfloor` arrays, `queen post#1`×12, `secondary purlin`, `roof insulation`, `2x6 roof build up`, `Wood Siding`).
FreeCAD 1.1.4 is installed at `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd` with `Assembly`, `BIM`, `Draft`, `Part`, `PartDesign`, `Sketcher`, `Spreadsheet`, `TechDraw`.

Reading path:
1. `probes/freecad-models/dump_source.py` — run `python3 probes/freecad-models/dump_source.py "/Users/Will/Documents/SketchUp/AutoSave_garage japanese insulation under rafters_2.skp"` to inspect exact layers, component definitions, counts, and world placements.
2. `tools/freecad_probe.py` — for rendering a GUI screenshot (`--gui`) of the resulting `.FCStd`.

Request:
1. Inspect `/Users/Will/Documents/SketchUp/AutoSave_garage japanese insulation under rafters_2.skp` using `dump_source.py` to map out the structural bays, rafter spacing, roof build-up layers (rafters, insulation/Thermax/Styrofoam, 1×6 planks/subfloor, drywall, queen posts/purlins).
2. Write `probes/freecad-models/garage-japanese-insulation/build.py` to build a clean, parametric FreeCAD model (`probes/freecad-models/garage-japanese-insulation/garage-japanese-insulation.FCStd`).
   - Use FreeCAD best practices: a master cross-section `Sketcher` sketch driving roof pitch, rafter depth, insulation/sheathing layer thicknesses, and wall height + `App::VarSet` or `Spreadsheet`; use `Draft` / `App::Link` arrays for repeated rafters (28), planks (54), and queen posts so the file stays fast and lightweight rather than duplicating 350 independent solids; organize peel-back layers (`Structure`, `Rafters`, `Insulation_Thermax`, `Planks_Subfloor`, `Drywall`, etc.) using `App::Part` / `App::DocumentObjectGroup` / `BIM` or `Assembly` containers so layers can be toggled cleanly.
   - Verify every solid is valid (`isValid()`) and `doc.recompute()` finishes with zero errors (and record recompute time in `notes.md`).
   - Verify parametricity: tweak a driving parameter (e.g. rafter spacing or roof pitch), recompute, confirm arrays/layers update cleanly, then save at nominal dimensions.
3. Render `probes/freecad-models/garage-japanese-insulation/preview.png` showing the finished FreeCAD model.
4. Write `probes/freecad-models/garage-japanese-insulation/notes.md` summarizing the workbenches/patterns used, recompute performance with ~350 arrayed instances, how layer visibility is organized, and what Napkin would need to produce a similar tree (G14).

Checks: Run `build.py` in `freecadcmd`, confirm `garage-japanese-insulation.FCStd` opens and recomputes with zero errors, `preview.png` is non-empty, and `tools/TEST_YOUR_CODE_FAST.sh` passes.

Response (gemini-cedar-1214-222816):
Branch: `gemini/h584-freecad-ref-garage-japanese-insulation` (commit `f8ff9c67`)

- Inspected `/Users/Will/Documents/SketchUp/AutoSave_garage japanese insulation under rafters_2.skp` via `probes/freecad-models/dump_source.py`.
- Wrote `probes/freecad-models/garage-japanese-insulation/build.py` generating `garage-japanese-insulation.FCStd` (321 objects, 118 checked shapes, 0 invalid, 0 errors, `76.6 ms` initial recompute):
  - `App::VarSet` (`Parameters`) driving building dimensions, 4:12 roof pitch, layer thicknesses, and array counts.
  - `Sketcher` `MasterCrossSection` (YZ_Plane) and `MasterPlan` (XY_Plane).
  - 6 `App::Part` peel-back layer containers (`01_Structure`, `02_Planks_Decking`, `03_Vapour_Barrier`, `04_Insulation_BuildUp`, `05_Rafters`, `06_Exterior_Cladding`).
  - `Draft.make_ortho_array(..., use_link=True)` link arrays for 108 T&G roof planks (`54 × 2`), 36 South wall planks (`2 × 18`), 26 arrayed rafters (`13 × 2` at 24 in OC + 2 gable rafters), and 6 Thermax panels (`3 × 2`), plus `App::Link` mirrors/instances for posts, queen posts, purlins, and north-slope assemblies.
- Verified parametricity (`RoofPitch` 4:12 → 6:12 and `RafterSpacing` 609.6 → 700.0 mm, `62.0 ms` / `58.7 ms` recompute) and reopen recompute in `freecadcmd` (`321` objects, `0` errors).
- Rendered `probes/freecad-models/garage-japanese-insulation/preview.png` via `tools/freecad_probe.py --gui` and documented patterns, recompute performance, and Napkin G14 takeaways in `probes/freecad-models/garage-japanese-insulation/notes.md`.

Result:
`python3 tools/freecad_probe.py probes/freecad-models/garage-japanese-insulation/build.py`: passed (`Initial recompute: 76.6 ms | objects=321 | shapes_checked=118 | invalid=[] | errors=[]`, parametricity `62.0 ms` / `58.7 ms`).
`freecadcmd` reopen check on `garage-japanese-insulation.FCStd`: passed (`REOPEN OK: 321 objects, 0 errors`).
`python3 tools/freecad_probe.py --gui probes/freecad-models/garage-japanese-insulation/preview.png ...`: passed (non-empty `preview.png`).
`tools/TEST_YOUR_CODE_FAST.sh`: passed (all 16 tools feature suites: 56+12+5+38+208+24+6+5+56+10+12+43+3+6+17+93 passed, 0 failed; viewport skipped, tools-only).
