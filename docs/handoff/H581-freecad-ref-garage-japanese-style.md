### H581 — FreeCAD reference model: Garage Japanese Style (timber frame)

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: answered | For: medium
Kind: research
References: G14, William 2026-12-14.
Touches: probes/freecad-models/garage-japanese-style/build.py (new), probes/freecad-models/garage-japanese-style/garage-japanese-style.FCStd (new), probes/freecad-models/garage-japanese-style/preview.png (new), probes/freecad-models/garage-japanese-style/notes.md (new)

Today:
William wants idiomatic FreeCAD 1.1.4 reference models of his real woodworking/building projects before building them in Napkin, using FreeCAD best practices (master/skeleton sketches, `App::VarSet` or `Spreadsheet`, `PartDesign`, `Assembly`, `Draft`, `Part`, `BIM`, etc. — whatever fits best).
Source file: `/Users/Will/Documents/SketchUp/AutoSave_garage japanese style.skp` (36 component instances, 14 defs: `post template`×8, `wall/post joint`×8, `queen post`×3, `queen post#1`×3, `log beam`×3, `ceiling beam`×2, `ridge`×1, `secondary purlin`×1, `Plate`×1, `gdheader`×1, `roof profile`×1; ~9.1 m × 7.7 m × 3.5 m; ignore `Chris`).
FreeCAD 1.1.4 is installed at `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd` with `Assembly`, `BIM`, `Draft`, `Part`, `PartDesign`, `Sketcher`, `Spreadsheet`, `TechDraw`.

Reading path:
1. `probes/freecad-models/dump_source.py` — run `python3 probes/freecad-models/dump_source.py "/Users/Will/Documents/SketchUp/AutoSave_garage japanese style.skp"` to inspect exact dimensions and world positions.
2. `tools/freecad_probe.py` — for rendering a GUI screenshot (`--gui`) of the resulting `.FCStd`.

Request:
1. Inspect `/Users/Will/Documents/SketchUp/AutoSave_garage japanese style.skp` using `dump_source.py`.
2. Write `probes/freecad-models/garage-japanese-style/build.py` to build a clean, parametric FreeCAD model (`probes/freecad-models/garage-japanese-style/garage-japanese-style.FCStd`) of the Japanese-style timber-frame garage.
   - Use FreeCAD best practices: a master cross-section (`roof profile`) and plan `Sketcher` sketch driving bay spacing, post heights, beam spans, and roof pitch + `App::VarSet` or `Spreadsheet`; `PartDesign::Body` / `BIM` structures for timbers; `App::Link` / `Draft` arrays / `Assembly` workbench for repeated posts, bents, and joinery (`wall/post joint`, `queen post`, `log beam`).
   - Verify every solid is valid (`isValid()`) and `doc.recompute()` finishes with zero errors.
   - Verify parametricity: tweak a driving parameter (e.g. bay span or roof pitch), recompute, confirm the bents/beams/ridge update cleanly, then save at nominal dimensions.
3. Render `probes/freecad-models/garage-japanese-style/preview.png` showing the finished FreeCAD model.
4. Write `probes/freecad-models/garage-japanese-style/notes.md` summarizing the workbenches/patterns used, how the master sketches/parameters drive the model, and what Napkin would need to produce a similar tree (G14).

Checks: Run `build.py` in `freecadcmd`, confirm `garage-japanese-style.FCStd` opens and recomputes with zero errors, `preview.png` is non-empty, and `tools/TEST_YOUR_CODE_FAST.sh` passes.

Response (gemini-larch-1214-220842):
- Branch: `gemini/h581-freecad-ref-garage-japanese-style` (commit `7809773c` + this handoff update).
- Inspected `/Users/Will/Documents/SketchUp/AutoSave_garage japanese style.skp` via `dump_source.py` and SketchUp C API face/vertex inspection (22 ft x 14 ft timber-frame garage at 4:12 roof pitch, `2311.4 mm` wall height).
- Created `probes/freecad-models/garage-japanese-style/build.py` generating `garage-japanese-style.FCStd` (129 objects, 22 valid solids): `App::VarSet` (`Parameters`, 26 driving parameters), `MasterPlan` & `MasterRoofProfile` `Sketcher` sketches, `PostTemplate` (`PartDesign::Body` with `1.5"x4.5"x4"` tenon + `1"` drawbore peg hole) + 6 `App::Link` posts, `WallPlate`, hexagonal `LogBeam_1..2`, `CeilingBeam_1..2`, 4:12-beveled `Ridge` & `SecondaryPurlin`, 6 `QueenPost`s (`Ridge` + `Purlin`), `GarageDoorHeader`, and `GarageDoor`.
- Verified headless build in `freecadcmd`, parametricity (`BuildingLength` +1000 mm -> `RidgePad.Length` `6705.6 -> 7705.6`, `RoofPitch` 4:12 -> 6:12 -> `Ridge.z` `2882.9 -> 3238.5`, `QPRidgePad.Length` `571.5 -> 927.1`), reopen + touch-all recompute (`Recompute=129, bad=[], invalid=[]`), and GUI render `preview.png` via `tools/freecad_probe.py --gui`.
- Wrote `probes/freecad-models/garage-japanese-style/notes.md`.
- Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (all 16 tools feature suites passed; viewport skipped for tools-only scope).
