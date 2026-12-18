### H632 — A blind hole on a fillet face follows the fillet's change (T405)

Author: opus-integrator | Date: 2026-12-18 | Status: answered | For: medium
Kind: feature
Item: T405
Completes: T405
References: T405, T404, T322, G02, G13

Today (2026-12-18): H629 (merged 3159be6c) drills a hole on a fillet's or chamfer's own face after that dress-up, cut
to its depth from the clicked point, square to the surface. Changing the fillet's radius (or chamfer's size) later
leaves a blind hole's sketch where it was, so it may start in the air or buried. Through holes are reseated by
`reseat_through_holes` (worker/hole.py).
Touches: worker/hole.py, worker/test_face_grid.py

Request:
- When the dress-up a blind hole sits on changes, the hole moves to the same place on the new surface (same position
  along the edge and the same angle round the curve, or the same share across a chamfer) and keeps its depth from the
  surface, square to it.
- If the spot no longer exists (radius shrunk past it), refuse the change with the reason (G10), as other edits do.
- Tests: grow and shrink the fillet under a blind hole at two angles; a chamfer resized; undo puts it back.

Response: `hold_blind_holes` / `move_blind_holes` (worker/hole.py) note each blind hole on a fillet's or chamfer's own face before an in-place change (fillet or chamfer op on the same edges, or a Properties edit of Radius/Size) and move its sketch after it: a fillet keeps the angle round the curve and the distance along the edge, a chamfer the share between its two long borders; the offset from the surface and the squareness are kept (a chamfer's normal change turns the sketch). A spot the new face doesn't have, or a hole that would then cut nothing, raises an OpError saying so; the sync's transaction takes the edit back (G10). Tests (worker/test_face_grid.py, 64 pass): a fillet at 20 and 65 degrees grown to 38, shrunk to 20 and back to 30, a chamfer 10 to 14, 6 and back; each checks the sketch's place and that the hole removes the same drill from the new surface. Quick green (1612). Not tried by hand; the refusal branch isn't tested (a 6 mm hole always still cuts on any face that exists, so I found no input that reaches it).
Changed from the brief: worker/fillet.py and worker/object_properties.py call the two helpers (one line each at the three places a dress-up is changed in place); Touches named only hole.py and test_face_grid.py.
Result: a blind hole on a fillet's or chamfer's face follows the dress-up when its radius or size changes.
