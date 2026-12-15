### H578 — FreeCAD reference model: Coffee Desk with Lee Valley Legs

Author: gemini-cedar-1214-2013 | Date: 2026-12-14 | Status: answered | For: small
Kind: research
References: G14, William 2026-12-14.
Touches: probes/freecad-models/coffee-desk/build.py (new), probes/freecad-models/coffee-desk/coffee-desk.FCStd (new), probes/freecad-models/coffee-desk/preview.png (new), probes/freecad-models/coffee-desk/notes.md (new)

Today:
William wants idiomatic FreeCAD 1.1.4 reference models of his real woodworking projects before building them in Napkin, using FreeCAD best practices (master/skeleton sketches, `App::VarSet` or `Spreadsheet`, `PartDesign`, `Assembly`, `Draft`, `Part`, `BIM`, etc. — whatever fits best).
Source file: `/Users/Will/Documents/Blender/coffee desk lee valley legs.blend` (a 2000 × 600 × 50 mm beveled tabletop with angled, mirrored Lee Valley metal legs; ignore the 180 decorative coffee beans, epoxy Geometry Nodes planes, and room walls).
FreeCAD 1.1.4 is installed at `/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd` with `Assembly`, `BIM`, `Draft`, `Part`, `PartDesign`, `Sketcher`, `Spreadsheet`, `TechDraw`.

Reading path:
1. `probes/freecad-models/dump_source.py` — run `python3 probes/freecad-models/dump_source.py "/Users/Will/Documents/Blender/coffee desk lee valley legs.blend"` to inspect exact dimensions and transforms.
2. `tools/freecad_probe.py` — for rendering a GUI screenshot (`--gui`) of the resulting `.FCStd`.

Request:
1. Inspect `/Users/Will/Documents/Blender/coffee desk lee valley legs.blend` using `dump_source.py` (and Blender CLI if you need leg cross-section/angle details).
2. Write `probes/freecad-models/coffee-desk/build.py` to build a clean, parametric FreeCAD model (`probes/freecad-models/coffee-desk/coffee-desk.FCStd`) of the desk (beveled tabletop + splayed/mirrored Lee Valley legs; skip the decorative coffee beans and room walls).
   - Use FreeCAD best practices: a master/skeleton `Sketcher` sketch (and/or `App::VarSet` / `Spreadsheet`) driving length, width, thickness, leg splay/inset, `PartDesign::Body` for parts, and `App::Link` / `Draft` mirror or `Assembly` workbench if applicable.
   - Verify every solid is valid (`isValid()`) and `doc.recompute()` finishes with zero errors.
   - Verify parametricity: in a quick check (without leaving mutated dimensions in the saved file), tweak a driving parameter (e.g. desk length), recompute, confirm dependent parts update cleanly, then save at nominal dimensions.
3. Render `probes/freecad-models/coffee-desk/preview.png` showing the finished FreeCAD model.
4. Write `probes/freecad-models/coffee-desk/notes.md` summarizing the workbenches/patterns used, how the master sketch/parameters drive the model, and what Napkin would need to produce a similar tree (G14).

Checks: Run `build.py` in `freecadcmd`, confirm `coffee-desk.FCStd` opens and recomputes with zero errors, `preview.png` is non-empty, and `tools/TEST_YOUR_CODE_FAST.sh` passes.

Response (gemini-hydrogen-coder, 2026-12-14):
- Branch: `gemini/h578-freecad-ref-coffee-desk`, commit `2a87224b` (+ handoff update).
- Inspected `/Users/Will/Documents/Blender/coffee desk lee valley legs.blend` with `probes/freecad-models/dump_source.py` and Blender CLI (`Plane.001`: 2000 × 600 × 50 mm with 5 mm bevel; `Cylinder`: 15 mm-rod Lee Valley hairpin leg with local X-mirror, boolean top trim against `Plane.001`, and 2-axis mirror across `Plane.001`).
- Built `probes/freecad-models/coffee-desk/build.py` generating `probes/freecad-models/coffee-desk/coffee-desk.FCStd` using `App::VarSet` (`Parameters`), `MasterSkeleton` (`Sketcher::SketchObject`), `Tabletop` (`PartDesign::Body` with `Pad` + `Chamfer` `UseAllEdges=True`), `Leg_FL` (`PartDesign::Body` with expression-driven `Yaw`/`Pitch`, `AdditivePipe` U-path, and horizontal `Pocket` top trim), and `Leg_FR`/`Leg_RL`/`Leg_RR` (`Part::Mirroring`).
- Verified `doc.recompute()` zero errors, `Shape.isValid() == True` and `len(Shape.Solids) == 1` on all 5 solids, and parametricity (`DeskLength + 400 mm` updates `Tabletop` and `Leg_FL` cleanly before restoring `2000 mm`).
- Rendered `probes/freecad-models/coffee-desk/preview.png` via `tools/freecad_probe.py --gui` and documented patterns and Napkin takeaways in `probes/freecad-models/coffee-desk/notes.md`.
- Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (all 16 tools feature suites; viewport skipped for tools-only).
