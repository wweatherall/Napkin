### H401 — The old bottom line stays after pulling the bottom of a box; a short picked edge shows no dashes (T320)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T320
Completes: T320
Kind: bug
Brief effort: files_read=3 questions=1 revisions=1 full=false

References: William's feedback `2026-12-08 210807` and `211323` (read them with
`python3 tools/READ_WILLIAMS_FEEDBACK.py "<name>" --no-mark`; their ops.json is the model up to that moment). William,
2026-12-09, correcting H386's reading: "I pulled the bottom of the box. It left behind the line that was formerly the
bottom of the box. I highlighted it." (the blue line in 210807's screenshot is his hover on it); "that line from earlier
is interfering with the fillets". On the Fillet edges: "They go amber and ghost through when you highlight them, but
the one edge wouldn't show as blue dashes when it was on the list. Perhaps because it was short." Edge names in the list
("Edge of Board 5" x 11): "would be nice to have; the amber highlight when you hover does make it fairly easy to check".
Today: Push/Pull's Pad/Pocket set `Refine = True` (worker/model.py ~856, ~888; worker/push.py ~943), so coplanar faces
should merge; dashes are `DASH_PT` 8 / `GAP_PT` 12 screen px (viewport/presenter.gd ~45, line.gdshaderinc
`dash_coverage`). Queued after H394 (push.py; H394 itself follows H393, fillet_tool.gd) and H398 (the line shader).

Touches: worker/push.py, worker/model.py, viewport/profiles.gd, viewport/document.gd, viewport/line.gdshaderinc,
viewport/tools/fillet_tool.gd, worker/scenario/ (one new file), viewport/tests/quick/push.gd, viewport/tests/quick/fillet.gd

Request:
1. **The leftover line**: replay 210807's ops.json on a seed (or a copy of the wall mount in `scratch/`) and find what
   the line is: a seam FreeCAD left between faces that should be one (Refine not applied, or a separate solid), or a
   Napkin drawing (a saved `line`/region kept after the pull; H386 named `r16` from `pp13`). Fix it at the source so
   pulling a face leaves no edge where the face used to be, as in SketchUp, and the bottom edges can be filleted as
   one edge each. A drawing the user drew on purpose and that still lies on a surviving face stays.
2. **Short picked edges**: a picked edge shorter on screen than one dash + gap draws solid (or with a dash centred on
   it), so every listed edge shows blue at any zoom. Check with an edge a few px long.
3. Edge names (optional, only if small): name a listed edge by where it is on the board ("Bottom front edge of
   Board 5"); else leave a Work list item.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; a scenario pulling a box's bottom face and checking the side faces are each one
face (no edge at the old bottom); quick steps: the same in the window, and a short picked edge drawing blue pixels.

Response:
1. **Leftover bottom line**: Replaying `2026-12-08 210807/ops.json` in `freecadcmd` showed the line at `z = 0` on `b5`'s `y = 120` face was a FreeCAD B-Rep seam between two faces (`normal = (0, 1, 6.93581e-7)` and `(0, 1, 0)`), not a Napkin drawing. `r16` was drawn from `[0, 119.999992370605, 11]` (float32 midpoint from `pp11`'s `9.49998474121094`) to `[0, 120, 0]`, tilting `Pocket001`'s front face by `7.63e-6` mm (`6.9e-7` rad) past OCCT's `Refine` tolerance so `Pad003` (`pp15`) couldn't merge them. Fixed in `worker/model.py` (`Model._add_face_wires_to_sketch`) by snapping near-equal `x`/`y` coordinates (within `TOL * 0.1 = 1e-4` mm) across polygonal (`Part.Line`) wire endpoints before creating sketch segments.
2. **Short picked edges**: Updated `line_screen_dist` in `viewport/line.gdshaderinc` (and its call site in `viewport/line.gdshader`) to take `period_px = dash_px + gap_px` and return `1.0` at both ends when a segment's screen length `len < period_px`, so short dashed edges draw solid blue at any zoom.
3. **Edge names**: Added `_edge_name` in `viewport/tools/fillet_tool.gd` so listed edges are named by their position on the board (e.g. `"Top front edge of Board 1"`, `"Front left edge of Board 1"`), and updated the two existing row-label assertions in `viewport/tests/quick/fillet.gd`.

Changed from the brief:
- `viewport/line.gdshader`: mechanical call-site update passing `dash_px + gap_px` to `line_screen_dist` (P73).

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed (parse 9 s, all 37 feature suites including `SCENARIO TESTS: 2211 passed, 0 failed`, `QUICK 970 passed, 0 failed` in 31.0 s).
