### H584 — FreeCAD reference model: Garage Japanese Insulation Under Rafters

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: open | For: large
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
