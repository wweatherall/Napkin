### H580 — FreeCAD reference model: Edmund's Bed

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: answered | For: medium
Kind: research
References: G14, William 2026-12-14.
Touches: probes/freecad-models/edmunds-bed/build.py (new), probes/freecad-models/edmunds-bed/edmunds-bed.FCStd (new), probes/freecad-models/edmunds-bed/preview.png (new), probes/freecad-models/edmunds-bed/notes.md (new)

Today:
William wants idiomatic FreeCAD 1.1.4 reference models of his real woodworking projects before building them in Napkin, using FreeCAD best practices (master/skeleton sketches, `App::VarSet` or `Spreadsheet`, `PartDesign`, `Assembly`, `Draft`, `Part`, `BIM`, etc. — whatever fits best).
Source file: `/Users/Will/Documents/SketchUp/edmunds bed.skp` (30 component instances, 9 defs: `post`×2, `end panel`×3, `side pannel`×2, `mattress`×1, `eye`×17, `front eyes`×2; ignore `Chris` and room `wall`×2 or keep walls as optional reference geometry).
FreeCAD 1.1.4 is installed at `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd` with `Assembly`, `BIM`, `Draft`, `Part`, `PartDesign`, `Sketcher`, `Spreadsheet`, `TechDraw`.

Reading path:
1. `probes/freecad-models/dump_source.py` — run `python3 probes/freecad-models/dump_source.py "/Users/Will/Documents/SketchUp/edmunds bed.skp"` to inspect exact dimensions and world positions.
2. `tools/freecad_probe.py` — for rendering a GUI screenshot (`--gui`) of the resulting `.FCStd`.

Request:
1. Inspect `/Users/Will/Documents/SketchUp/edmunds bed.skp` using `dump_source.py` (and extend a quick local inspection if you need exact curve/profile vertices for `eye` / `front eyes`).
2. Write `probes/freecad-models/edmunds-bed/build.py` to build a clean, parametric FreeCAD model (`probes/freecad-models/edmunds-bed/edmunds-bed.FCStd`) of Edmund's bed.
   - Use FreeCAD best practices: master/skeleton `Sketcher` sketches + `App::VarSet` or `Spreadsheet` driving mattress size, post dimensions, panel heights, and eye pattern spacing; `PartDesign::Body` for parts; `App::Link` / `Draft` arrays / `Assembly` workbench where applicable.
   - Verify every solid is valid (`isValid()`) and `doc.recompute()` finishes with zero errors.
   - Verify parametricity: tweak a driving parameter (e.g. bed length or width), recompute, confirm panels/posts/patterns update cleanly, then save at nominal dimensions.
3. Render `probes/freecad-models/edmunds-bed/preview.png` showing the finished FreeCAD model.
4. Write `probes/freecad-models/edmunds-bed/notes.md` summarizing the workbenches/patterns used, how the master sketch/parameters drive the model, and what Napkin would need to produce a similar tree (G14).

Checks: Run `build.py` in `freecadcmd`, confirm `edmunds-bed.FCStd` opens and recomputes with zero errors, `preview.png` is non-empty, and `tools/TEST_YOUR_CODE_FAST.sh` passes.

Response (gemini-cedar-1214-220328):
- Inspected `/Users/Will/Documents/SketchUp/edmunds bed.skp` via `probes/freecad-models/dump_source.py` and SketchUp C API edge/transform inspection (lofted twin bed at `Z = 1444.71 mm` under `2438.40 mm` ceiling, 2×8 frame panels, tilted `21.9°` upper head panel, two `19.05 mm` ceiling posts, and 7+5 rope tie-down `eye`s).
- Wrote `probes/freecad-models/edmunds-bed/build.py` building `edmunds-bed.FCStd` with `App::VarSet` (`Parameters`), `MasterPlan` and `MasterElevation` `Sketcher` sketches, `PartDesign::Body` parts (`Mattress`, `SidePanel_Left`, `EndPanel_Foot`, `Post`, `Eye`), `App::Link` instances (`SidePanel_Right`, `EndPanel_Head`, `EndPanel_Headrest`, `Post_Back`, `Eye_EndTemplate`), `Draft` `OrthoArray` link arrays (`SideEyes`, `EndEyes`), and an `App::Part` assembly (`EdmundsBed`).
- Verified all solids (`isValid()`, positive volume), parametric resize (`MattressLength +200 mm`, `MattressWidth +150 mm`), and clean reopen recompute via `python3 tools/freecad_probe.py probes/freecad-models/edmunds-bed/build.py`.
- Rendered `probes/freecad-models/edmunds-bed/preview.png` via `tools/freecad_probe.py --gui` and documented the architecture and Napkin G14 takeaways in `probes/freecad-models/edmunds-bed/notes.md`.

Result:
- `python3 tools/freecad_probe.py probes/freecad-models/edmunds-bed/build.py` — passed (0 errors, all solids valid, parametric resize & reopen verified).
- `python3 tools/freecad_probe.py --gui probes/freecad-models/edmunds-bed/preview.png probes/freecad-models/edmunds-bed/build.py -- --gui-prep` — passed (`preview.png` rendered cleanly).
- `tools/TEST_YOUR_CODE_FAST.sh` — passed (all 16 tools feature suites passed; viewport skipped for tools-only).
