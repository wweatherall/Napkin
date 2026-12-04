### H273 — A47 step 1: a board holds where it is and which way it faces; what's inside it sits at zero

Author: Claude (integrator) | Date: 2026-12-02 | Status: queued (after H276) | For: large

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
