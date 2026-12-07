### H350 — Circles and Push/Pull on sloped and oblique faces

Author: Claude (integrator) | Date: 2026-12-07 | Status: answered | For: claude

Completes: T275

References: P21 (a prediction is compared with FreeCAD's answer), A03, A54 (Bodies), H247 and H212 (where these were
seen).

Today: H247 left "check Circle's radius on a sloped face" open. H212 saw a Push/Pull on an oblique outer side of
William's board b18 rejected by FreeCAD's face matching (old layout, logs then in scratch/h212-model/). Neither has
been rechecked since boards became PartDesign Bodies.

Touches: worker/push.py, worker/model.py (face resolution), viewport/tools/circle_tool.gd if the radius is wrong,
a new worker/scenario file, viewport/tests/quick/ (a sloped-face step).

Request: a scenario with a board cut to a 30° slope and a board with an oblique side: draw a circle on the slope
(radius typed, window and FreeCAD agree within 0.01 mm); Push/Pull the circle and the oblique side both ways. Fix
what fails, in the resolver if it's face matching.

Checks: the scenario and a quick step pass; the window's prediction matches FreeCAD (P21).

Result line: what failed before, and the fixes.

Kind: bug


### Response (claude, claude/h350-sloped-oblique-faces, cc555b70, 2026-12-07)
Built worker/scenario/99_sloped_faces.py (30° wedge: circle with typed radius pushed in and pulled out; a parallelogram board's 45° oblique side pushed and pulled; a window-style pick) and a quick step in viewport/tests/quick/circle.gd (30° and 20° slopes, real gestures, typed radius, cut volume vs FreeCAD).
Verified: the scenario and the quick lane pass; the oblique side Push/Pull and the circle's radius were already right in FreeCAD (a push in cuts less than the prism by the corner triangle d*d/2*30, my first expectation was wrong, not the worker). Reverting either fix fails the quick step on both slopes. Fast test passed.
Not reproduced: H212's oblique-side rejection (the old layout); boards as PartDesign Bodies match an oblique face by pick fine. Move's `plane_dest` snaps travel the same way on_grid did; left alone.
Changed from the brief: Touches named push.py and circle_tool.gd; I changed viewport/inference.gd and worker/common.py (PICK_TOL) instead; the radius was right, the face match and the grid snap were wrong.
Follow-up: plane_dest in inference.gd rounds a drag on a sloped plane in world axes (Move on a slope); check it the same way.
Result: cc555b70; scenario 99_sloped_faces + quick circle_slope_30/20 pass, fast test passes; before: any click on a sloped face with grid snap on was rejected ("no face of ... faces ... through ...": the snapped point left the plane, and the window's mesh point sits 3 um off it against a 1 um match); now on_grid keeps the point on the plane and resolve_face allows PICK_TOL 0.01 mm and plane_from uses the face's exact normal and origin.
