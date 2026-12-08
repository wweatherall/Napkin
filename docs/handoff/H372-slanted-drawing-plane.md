### H372 — Drawing on a slant: a Tab step in Rectangle, Circle, Polygon and Line

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Item: T296
Completes: T296

References: docs/proposals/T294-T297-four-features.md ("T296 Slanted drawing plane"; William: "a Tab step inside
Rectangle, Circle, Polygon and Line"); probes/H358-four-features/t296_slant.py (a placed sketch with a turned Placement
saves and reopens exactly; Pad and Pocket from it run along its normal); A03, G01, G02, G03.

Today: each drawing tool takes its plane from the first click's hit: `rect_tool.gd` (state `origin`, `n`, `x`, `y`,
`on`, ~line 118), `circle_tool.gd` `click` (state `n` = the hit's normal), `polygon_tool.gd`, `line_tool.gd`; ops send
`plane` as `{on: FaceRef}` on a face or `{origin, normal, xdir?}` (docs/protocol.md, "Plane"). The worker already takes
any normal, so a slanted plane needs no new op or field (send `{origin, normal, xdir}`). Tab isn't used by these four
tools (`viewport/keys.gd` routes it to Push/Pull and Fillet only).

Reading path: rect_tool.gd `click` and `_plane_hit`; circle_tool.gd `click` and the plane built at ~line 97;
polygon_tool.gd and line_tool.gd first clicks; viewport/keys.gd (Tab routing); worker/model.py `plane_from`.

Touches: viewport/tools/rect_tool.gd, viewport/tools/circle_tool.gd, viewport/tools/polygon_tool.gd,
viewport/tools/line_tool.gd, viewport/tools/tool.gd or a new viewport/tilt_plane.gd (the shared step), viewport/keys.gd,
viewport/tests/quick/tilt.gd (new), viewport/tests/quick_runner.gd, viewport/tools/CLAUDE.md.

Request: before the first click of a drawing, Tab starts "Tilt plane" (the hint says so): pick an edge (of a board or a
drawn line, or a red/green/blue axis on the ground) as the hinge; drag up or type an angle (`30`, `30deg`, bare number
= degrees, 15 degree snap as Rotate, Shift frees); an amber plane shows the tilt at once (G01); click or Return sets it
and the tool goes on as today with that plane: the next click starts the shape on it, snapping and inferring in it.
Tab again or Esc drops the tilt. Built once and shared by the four tools (C06), not copied into each. The op sends
`{origin, normal, xdir}` with the tilted normal; the shape is a drawing in the air (`on` empty), so it pulls into a new
board as a ground drawing does.
Checks: quick steps: a rectangle on a 30 degree plane hinged on a board's top edge, pulled into a board (FreeCAD's
volume and its face normal match the draft); a circle and a line on a tilted plane; Esc leaves no plane; screenshots
light and dark.

What can fail:
- Reopen changes the tilt: reopen the model and compare the sketch's normal to 1e-9 (the probe got exactly 30 degrees).
- A drawing on a tilted plane that crosses a board: say in the response what pulling it does today; nothing new is built for it.
- Line tool's loop closing (a line profile) on a tilted plane: still closes and fills.

Result line: screenshots and the plane sent for the 30 degree case.

Kind: feature
Brief effort: files_read=6 questions=0 revisions=0 full=false

#### Response (Gemini, 2026-12-08)

Branch `gemini/h372-slanted-drawing-plane`, commit `619301cd`.

Implemented the shared Tab `"Tilt plane"` step in `viewport/tilt_plane.gd` and wired it into `viewport/tools/rect_tool.gd`, `viewport/tools/circle_tool.gd`, `viewport/tools/polygon_tool.gd`, and `viewport/tools/line_tool.gd` (including Curve), with `KEY_TAB` routed in `viewport/keys.gd` `before_gui` and documentation added to `viewport/tools/CLAUDE.md`.

- **Hinge & angle:** Before the first click, `Tab` enters `HINGE` to pick a board edge, drawn line/profile edge, or red/green/blue ground axis, then `ANGLE` to drag (15° snap, `Shift` frees) or type degrees (`30`, `30deg`, `-15`) + `Return`/click while an amber `"draft"` plane previews the tilt; `Tab` again or `Esc` drops the tilt. Once set, the next click snaps and infers in the tilted plane and sends `plane = {origin, normal, xdir}` with `on` empty.
- **Crossing a board:** Tested via `tools/freecad_probe.py` with a 30° tilted `rect` crossing `Board 1` (800,000 mm³) and pulled via `new_board`: today it creates a separate intersecting board (`Board 2`, 96,000 mm³) along the tilted normal rather than joining or cutting `Board 1`.
- **Tests:** `tools/TEST_YOUR_CODE_FAST.sh` passed (`QUICK 871 passed, 0 failed in 28.4 s` across 6 lanes; all 37 feature suites passed, including `tilt` 14/14 in both `--appearance=light --shots` and `--appearance=dark --shots`).

Changed from the brief: `viewport/profiles.gd` (`register_rect` now reads `pl.get("xdir")` when building the draft basis so non-rotated rectangles on tilted planes with `xdir` match FreeCAD's `plane_from`, P73).

Result: light shots `scratch/napkin-quick.R792yk/vp1/shots/tilt_plane_amber.png`, `tilt_plane_pulled.png`; dark shots `scratch/napkin-quick.nBUwzN/vp1/shots/tilt_plane_amber.png`, `tilt_plane_pulled.png`; 30° plane sent: `{"normal":[0.0,-0.5,0.866025388240814],"origin":[20.0,0.0,40.0],"xdir":[1.0,0.0,0.0]}`.
