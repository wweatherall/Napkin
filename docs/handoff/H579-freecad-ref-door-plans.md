### H579 — FreeCAD reference model: Door Plans (5-panel rail-and-stile door)

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: open | For: small
Kind: research
References: G14, William 2026-12-14.
Touches: probes/freecad-models/door-plans/build.py (new), probes/freecad-models/door-plans/door-plans.FCStd (new), probes/freecad-models/door-plans/preview.png (new), probes/freecad-models/door-plans/notes.md (new)

Today:
William wants idiomatic FreeCAD 1.1.4 reference models of his real woodworking projects before building them in Napkin, using FreeCAD best practices (master/skeleton sketches, `App::VarSet` or `Spreadsheet`, `PartDesign`, `Assembly`, `Draft`, `Part`, `BIM`, etc. — whatever fits best).
Source file: `/Users/Will/Documents/SketchUp/Door Plans.skp` (a 5-panel rail-and-stile door: 2 stiles `133.3×46.3×1981.2 mm`, 1 bottom rail `495.3×46.3×184.1 mm`, 5 upper/mid rails `495.3×46.3×133.3 mm`, 5 panels `495.3×19.0×226.1 mm`, and 5 beveled `45` moldings `495.3×9.5×226.1 mm`; ignore `Chris` and `background`).
FreeCAD 1.1.4 is installed at `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd` with `Assembly`, `BIM`, `Draft`, `Part`, `PartDesign`, `Sketcher`, `Spreadsheet`, `TechDraw`.

Reading path:
1. `probes/freecad-models/dump_source.py` — run `python3 probes/freecad-models/dump_source.py "/Users/Will/Documents/SketchUp/Door Plans.skp"` to inspect exact dimensions and world positions.
2. `tools/freecad_probe.py` — for rendering a GUI screenshot (`--gui`) of the resulting `.FCStd`.

Request:
1. Inspect `/Users/Will/Documents/SketchUp/Door Plans.skp` using `dump_source.py`.
2. Write `probes/freecad-models/door-plans/build.py` to build a clean, parametric FreeCAD model (`probes/freecad-models/door-plans/door-plans.FCStd`) of the 5-panel door.
   - Use FreeCAD best practices: a master elevation `Sketcher` sketch (and/or `App::VarSet` / `Spreadsheet`) driving door height, width, thickness, stile/rail widths, and panel spacing; `PartDesign::Body` for unique parts; `App::Link` / `Draft` arrays / `Assembly` workbench where appropriate for repeated rails, panels, and 45° trim.
   - Verify every solid is valid (`isValid()`) and `doc.recompute()` finishes with zero errors.
   - Verify parametricity: tweak a driving parameter (e.g. door width or height), recompute, confirm rails/panels/stiles update cleanly, then save at nominal dimensions.
3. Render `probes/freecad-models/door-plans/preview.png` showing the finished FreeCAD model.
4. Write `probes/freecad-models/door-plans/notes.md` summarizing the workbenches/patterns used, how the master sketch/parameters drive the model, and what Napkin would need to produce a similar tree (G14).

Checks: Run `build.py` in `freecadcmd`, confirm `door-plans.FCStd` opens and recomputes with zero errors, `preview.png` is non-empty, and `tools/TEST_YOUR_CODE_FAST.sh` passes.
