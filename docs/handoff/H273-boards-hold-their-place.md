### H273 — A47 step 1: a board holds where it is and which way it faces; what's inside it sits at zero

Author: Claude (integrator) | Date: 2026-12-02 | Status: answered | For: large

Covers: T183 (step 1 of 3: H274 arrays and assemblies, H275 old files)

References: A47 (William, 2026-12-02; replaces A46): whatever holds an object holds its position, and the main
object inside sits at 0,0,0. A board holds its whole pose, rotation included ("the rotation should be stored in the
3d shape if there is one, but the 2d shape if not"). A mirror's position is its plane; its own Placement stays at
zero. G02, G14, G08, I80. The report: docs/proposals/T183-placements.md (H270) — read "The trial", "What broke, and
why", "Rotation" and "What it would take" first.

Start from: the local branch `claude/h270-placement-trial-trial` (three commits, ~10 lines: rectangle board at the
start corner, hidden definition at zero, array start following its first board). Take steps 1 and 2; leave step 3
(arrays) to H274. The probes in probes/H270-placement-inventory/ (`inventory.py`, `old_file.py`, `run.sh`) print
every placement FreeCAD keeps; rerun them before and after and keep the output in the probe folder.

Reading path: worker/push.py `_new_board_op`; worker/circle.py, worker/polygon.py, worker/line.py (line-drawn
regions), worker/drawing.py (drawn on a face, I80); worker/move.py `op_make_component`; worker/mirror.py;
worker/plane_fit.py `resize_face`, `_restore`, `grain_world`; viewport/property_panel.gd (the Placement column).

Touches: worker/push.py, worker/circle.py, worker/polygon.py, worker/line.py, worker/drawing.py, worker/move.py
(op_make_component only), worker/mirror.py, worker/plane_fit.py, worker/test_native.py,
worker/test_properties.py, worker/scenario/ (98_small_distances, 97_plane_fit_refit, 99_fit_composite, a new
numbered file), tests/reference/ (only if a recorded suite's numbers change), probes/H270-placement-inventory/.

Request:
1. Every way of making a board places the board where its drawing started and puts the drawing at zero inside it:
   rectangles (the trial's step 1), circles and polygons (the board at the centre), line-drawn regions and boards
   pulled from a face (stored as shapes, not sketches: move the shape to zero; its start corner is the first point
   drawn). Drawings on a face keep their place on that face (I80).
2. The whole pose on the board: the board's Placement carries the rotation as well, the drawing inside is truly at
   zero, the extrusion's direction is (0, 0, 1) in the board. A 2D shape not yet pulled into a board holds its own
   rotation. Check grain defaults and fit frames still follow (`grain_world`).
3. The hidden definition at zero (the trial's step 2); a link adds nothing beyond where it is.
4. A mirror's own Placement stays at zero; its plane is its position.
5. Fits: keep a pushed or restored low end inside the board (as today) unless moving the board is as small; say which
   you did and why.
6. Fix the six checks that read today's numbers and the three test helpers that crashed, as the report's table says
   (each a line or a few). The window needs no change: confirm the Properties panel's position fields now show where
   a board is.

Checks (H276 retires worker/test_plane_fit.py: a check the T183 report lists there is fixed in its twin in
worker/scenario/99_fit_composite.py): a new scenario file that draws each kind of board (rectangle, circle, polygon, line region, face pull, one
tilted on a wall) and asserts the board's Placement is where it is and faces the right way, the drawing inside is at
zero, and every world box matches today's; the full feature suite and the full test pass; `inventory.py` output before
and after in the probe folder.

Result line: which ways of making a board were converted; the checks changed and why; inventory before/after.

Brief effort: files_read=6 questions=4 revisions=0 full=false
Kind: feature

#### Response (Claude, opus-coder, 2026-12-03)

Branch `claude/h273-boards-hold-their-place`, code at a1a92f5 (on top of the trial's steps 1, 2 and 4, cherry-picked;
step 3, arrays, left for H274).

1. Every way of making a board now goes through one helper, `push.py _board_pose`: a rectangle's board sits at its
   start corner, a circle's or polygon's at its centre, a line-drawn outline's at its first point, a region's at its
   outline's first point, a face pull's at the face's lowest corner in its own axes. A board drawn on another board's
   face is placed the same way, on that face (I80); loose drawings not yet pulled keep their own pose.
2. The whole pose is on the board: its Placement turns z onto the drawing's normal and x onto the drawing's x (for
   line drawings, regions and faces: world X on a level plane, level otherwise, as `plane_from` does). The drawing
   inside is at the identity Placement and the extrusion's Dir is exactly (0, 0, 1), or (0, 0, -1) for a board pulled
   the other way. Shapes (line outlines, regions, face pulls) are baked into the board's frame with
   `transformShape(m, copy=True)`: `transformGeometry` turned exact arcs into B-splines (the arc and lens checks
   caught it), and a face read off a moved board carries its own Location, which is folded in first.
   Grain: `board_axes` reads the tip's own (local) box and `grain_world` turns it by the board's rotation, so grain
   now follows a tilted board's real long edge; the new scenario checks it.
3. Hidden definition at zero: the trial's step 2, unchanged; the link holds where the board is (scenario check).
4. Mirrors: no code needed. `mirror.py` never writes a Part::Mirroring's Placement and moves shift its plane
   (`Base`); the new scenario checks it stays at zero after a mirror and a move.
5. Fits: kept the pushed or restored low end inside the board (the extrusion's Placement shift in `resize_face` and
   `_restore`), as today. Moving the board instead would move every link, copy and array that reads the board's
   Placement for a change that's about the board's length, not where it is; and every fit test passes as is.
6. The report's six checks and three helpers: the three helpers were fixed on the trial (step 4); the checks now read
   world numbers (`test_native` and its twin in `99_fit_native`), compare before and after (`98_small_distances`),
   and expect 380 (`97_plane_fit_refit`: the expression now writes where the board is). The Properties panel needs no
   change: for a wall board moved by -1180 it reports Placement.Base (-180, 1000, 100) and the wall's rotation
   (checked through `object_properties.inspect`).

Checks: new `worker/scenario/85_board_pose.py` (rectangle, circle, polygon, line outline, region, face pull, drawn
on a face, on a wall, tilted; plus tilted grain, a mirror and a linked copy): each board's Placement is its start and
faces the right way, the drawing and extrusion inside sit at zero, every world box equals main's. On main it fails
25 pose checks and passes every box check; on the branch 113/0, 114/0 with `--deep`.
Full feature suite: all pass (scenario 1265/0, native 87/0, properties 105/0). Deep scenario 1299/0. Quick test passed.
Inventory: `probes/H270-placement-inventory/before_H273.txt` (main 57c3c3d) and `after_H273.txt`, six new examples;
the world boxes are identical in all 16.

Changed from the brief: Touches listed the scenario files to change; I also changed `worker/scenario/99_regions.py`
(19 region checks read the drawing's bounds inside the board, now local; they read it in the world) and
`worker/scenario/99_fit_native.py` (the twin of the test_native check); both are the same one-line fix the report
describes, a mechanical consequence (P73).
Changed from the brief: "the extrusion's direction is (0, 0, 1) in the board"; a board pulled down from its drawing
has (0, 0, -1); flipping the board instead would put the drawing at the far face, not at zero.
Changed from the brief: no edits to circle.py, polygon.py, line.py, drawing.py, mirror.py or plane_fit.py; each
already builds at whatever centre and axes it's given, so `_new_board_op` passes zero.
Follow-up: H274 (arrays hold the row and the gap) builds on this; H275 (old files) can rebuild from the journal, since
every op still refers to world geometry.
Follow-up: a face pull's "start corner" is the face's lowest corner in its own axes (no point was drawn); a line
outline's is the first point of its outline. William may want another rule.

Result: a1a92f5; full feature suite and quick test pass, deep scenario 1299/0, new 85_board_pose.py 113/0; every new board (rect, circle, polygon, line outline, region, face pull, on a face, wall, tilted) holds its whole pose with the drawing at zero, world boxes unchanged in all 16 inventory examples
