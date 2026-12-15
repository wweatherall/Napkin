### H582 — FreeCAD reference model: Parametric Garage (garage.blend / garagepara.blend)

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: open | For: large
Kind: research
References: G14, William 2026-12-14.
Touches: probes/freecad-models/garage-parametric/build.py (new), probes/freecad-models/garage-parametric/garage-parametric.FCStd (new), probes/freecad-models/garage-parametric/preview.png (new), probes/freecad-models/garage-parametric/notes.md (new)

Today:
William wants idiomatic FreeCAD 1.1.4 reference models of his real woodworking/building projects before building them in Napkin, using FreeCAD best practices (master/skeleton sketches, `App::VarSet` or `Spreadsheet`, `PartDesign`, `Assembly`, `Draft`, `Part`, `BIM`, etc. — whatever fits best).
Source files: `/Users/Will/Downloads/3D Printing/garagepara.blend` (and its non-parametric counterpart `/Users/Will/Downloads/3D Printing/garage.blend`). The Blender model has 22 meshes using `MIRROR`, `ARRAY`, `BOOLEAN` (wall openings), `SOLIDIFY`, 18.4° sloped roof planes, 4 curved/arched beams (`Circle`..`Circle.003`), and 19 `HOOK` modifiers driven by 4 parametric empties: `Empty Building Width`, `Empty Overhang Upper Part`, `EmptyPeak`, and `EmptyPurlin`.
Note: Check Blender's scene unit scale when dumping (`garage.blend` may have non-1.0 scene scale, since raw `matrix_world * 1000` printed 100× larger numbers — inspect `bpy.context.scene.unit_settings.scale_length` and real proportions!).
FreeCAD 1.1.4 is installed at `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd` with `Assembly`, `BIM`, `Draft`, `Part`, `PartDesign`, `Sketcher`, `Spreadsheet`, `TechDraw`.

Reading path:
1. `probes/freecad-models/dump_source.py` — run `python3 probes/freecad-models/dump_source.py "/Users/Will/Downloads/3D Printing/garagepara.blend"` (and inspect `bpy.context.scene.unit_settings` + Hook targets in Blender CLI).
2. `tools/freecad_probe.py` — for rendering a GUI screenshot (`--gui`) of the resulting `.FCStd`.

Request:
1. Inspect `/Users/Will/Downloads/3D Printing/garagepara.blend` (and `garage.blend`) in Blender CLI to read the real-world scale, exact proportions, boolean openings, roof pitch, curved beams, and how the 4 empties (`Building Width`, `Peak`, `Purlin`, `Overhang Upper Part`) drive the geometry.
2. Write `probes/freecad-models/garage-parametric/build.py` to build a clean, truly parametric FreeCAD model (`probes/freecad-models/garage-parametric/garage-parametric.FCStd`).
   - Use FreeCAD best practices: master cross-section and plan `Sketcher` sketches + `App::VarSet` (or `Spreadsheet`) exposing `BuildingWidth`, `PeakHeight`, `PurlinPos`, `Overhang` (and wall/door/window dimensions); `PartDesign` / `BIM` / `Part` / `Draft` arrays & mirrors / `Assembly` workbench as appropriate.
   - Verify every solid is valid (`isValid()`) and `doc.recompute()` finishes with zero errors.
   - Verify parametricity: in a verification pass, change each of the 4 driving parameters (`BuildingWidth`, `PeakHeight`, `PurlinPos`, `Overhang`), recompute, confirm roof slopes, beams, walls, openings, and mirrors follow with zero errors, then save at nominal dimensions.
3. Render `probes/freecad-models/garage-parametric/preview.png` showing the finished FreeCAD model.
4. Write `probes/freecad-models/garage-parametric/notes.md` summarizing the workbenches/patterns used, how the master sketches/VarSet replace Blender's Hooks, and what Napkin would need to produce a similar tree (G14).

Checks: Run `build.py` in `freecadcmd`, confirm `garage-parametric.FCStd` opens and recomputes with zero errors, `preview.png` is non-empty, and `tools/TEST_YOUR_CODE_FAST.sh` passes.
