### H582 — FreeCAD reference model: Parametric Garage (garage.blend / garagepara.blend)

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: answered | For: large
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

Response (gemini-elm-1214-221336, branch `gemini/h582-freecad-ref-garage-parametric`, commit `85e03e35`):
- Inspected `/Users/Will/Downloads/3D Printing/garagepara.blend` and `garage.blend` in Blender CLI (`unit_settings.scale_length = 0.001`, `1 BU = 10 mm`; `4200 × 5400 mm` footprint, `2000 mm` posts, `2926.5 mm` peak, `300 mm` gable overhang, `PurlinPos = 3100 mm`, 4 arched tie beams, and 4 wall openings).
- Wrote `probes/freecad-models/garage-parametric/build.py` generating `garage-parametric.FCStd` (`227` objects across `TimberFrame`, `Roof`, and `Enclosure` `App::Part` sub-assemblies, driven by `App::VarSet` `Parameters`, `MasterPlan`/`MasterCrossSection` sketches, `PartDesign::Body` `Pad`/`Pocket`/`AdditivePipe`, `Draft` link arrays, and `Part::Mirroring`).
- Verified all nominal solids (`isValid() == True`), parametric recompute across `BuildingWidth=5200 mm`, `PeakHeight=3400 mm`, `PurlinPos=3500 mm`, and `Overhang=500 mm` (`75` dependent objects recomputed with zero errors), and reopen+recompute in `freecadcmd`.
- Rendered `probes/freecad-models/garage-parametric/preview.png` via `tools/freecad_probe.py --gui` and documented the architecture and G14 takeaways in `probes/freecad-models/garage-parametric/notes.md`.

Result:
- `python3 tools/freecad_probe.py probes/freecad-models/garage-parametric/build.py`: passed (`[nominal OK] 227 objects`, 4/4 `[parametric OK]`).
- `python3 tools/freecad_probe.py --gui probes/freecad-models/garage-parametric/preview.png probes/freecad-models/garage-parametric/build.py`: passed (`preview.png` rendered and visually verified).
- `freecadcmd` reopen + `doc.recompute()`: passed (`227` objects, `0` errors).
- `./tools/TEST_YOUR_CODE_FAST.sh`: passed (all 16 tools feature suites, `0` failed; viewport skipped for tools-only scope).
