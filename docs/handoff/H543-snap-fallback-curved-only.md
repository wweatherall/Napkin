### H543 — Snap: the straight-edge fallback only on a curved face (T350)

Author: Claude (integrator) | Date: 2026-12-13 | Status: open | For: medium

Item: T350
Completes: T350
Kind: bug
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: H397 added a fallback to `viewport/inference.gd` `snap()`: when `point()` finds nothing on a picked body,
`_straight_edge_near(screen)` snaps to a nearby straight edge and `_flat_face_normal_near` swaps in the flat face's
normal. It was meant for a curved (fillet) face beside a straight edge (T313), but runs on any picked body, so on a
flat face it takes a neighbour's edge point over the face point. H504 found it: movetest's b11 lands at x 580-600, its
reference says 420-440. H541 had refreshed movetest with the bug in it; that refresh is reverted (1b7b2c2a).

Touches: viewport/inference.gd (`snap`), viewport/tests/quick/guides.gd, tests/reference/movetest (not the snap() callers in viewport/tools/: the result's shape is unchanged)

Request:
1. Run the fallback only when the picked face is curved (the reason it exists: T313's fillet). Decide "curved" from what
   the viewport already has (e.g. the picked triangles' normals near the hit differing from `p.normal`, or the
   `_curved_cache` segments around the hit); say which and why in your response. A flat face with no point snap goes
   to `on_grid(p)` as before H397.
2. A quick step in `viewport/tests/quick/guides.gd`: on a flat face, a pointer within the edge radius of a neighbour
   board's edge but off its own snaps keeps the face point. H397's fillet steps still pass.
3. Run the Move suite (`tools/fulltest.sh`, movetest): b11 back at x 420-440. Then refresh `tests/reference/movetest`
   and show its diff changes only fields that moved on main since H297 (ties, broken_ties, fillets, Extrude→Pad and the
   like), never a board's position or size; if a position changes, stop and say which.

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; movetest matches its refreshed reference.

Response —

Resolution:
