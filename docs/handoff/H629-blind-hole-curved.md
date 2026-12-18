### H629 — A blind hole into a curved face removes nothing (T404)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: medium
Kind: bug
Item: T404
Completes: T404
References: T404, T400, G10, G13

Today (2026-12-18): H627 (curved-face grid, merged 5539512e) found while testing: a BLIND hole into a board's curved
side (a 60 mm fillet face; depth 10 at 40 degrees round the fillet) leaves the board's volume unchanged, yet FreeCAD
reports ok. A through hole at the same spot works. worker/hole.py has a "removes nothing" refusal; it didn't fire.
The Hole tool now snaps to a grid on curved faces, so people will make these holes.
Touches: worker/hole.py, worker/test_native.py, worker/test_face_grid.py
(not viewport files: the op the window sends is right; say so if you find otherwise)

Request:
- Find why the blind hole cuts nothing on a curved face (start depth measured from the wrong point? direction along
  the surface normal at the point vs the face's axis?) and fix it so the hole is cut to its depth from the surface
  at the clicked point, square to the surface there.
- Find why the "removes nothing" check didn't fire, and make it fire for any hole that changes no volume (G10).
- Origin: say which change or brief made each of the two faults.
- Tests: blind holes on a fillet face at several angles and on a cylinder's side, checking volume removed and hole
  depth from the surface; the refusal when a hole misses.
