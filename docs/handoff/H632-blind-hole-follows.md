### H632 — A blind hole on a fillet face follows the fillet's change (T405)

Author: opus-integrator | Date: 2026-12-18 | Status: open | For: medium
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
