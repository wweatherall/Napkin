### H543 — Snap: the straight-edge fallback only on a curved face (T350)

Author: Claude (integrator) | Date: 2026-12-13 | Status: answered | For: medium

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

Response — Gated `snap()`'s `_straight_edge_near(screen)` fallback in `viewport/inference.gd` on `_is_curved_face(p, screen)`. `_is_curved_face` probes `pick_board(screen + off)` at 3 px and 7 px in the 4 cardinal directions on the same body (skipping rects) and returns `true` when any adjacent facet has `0.85 < p.normal.dot(q.normal) < 0.9998`. We chose nearby picked-triangle normals over `_curved_cache` edge segments because a long fillet's curved arc edges sit only at its ends (e.g. x=0 and x=200 when hovering at x=64), whereas surface normals vary smoothly right around the hit; meanwhile on a flat face, any boundary edge within `edge_px` lies on the face's plane so `point()` already snaps to it before reaching the fallback. Added `guides_flat_near_neighbour` in `viewport/tests/quick/guides.gd` (keeps the flat face point at z=20 instead of snapping to a neighbour board's edge at z=60); H397's `guides_fillet` (4/4) and `guides_fillet_corner` (2/2) still pass. Ran `movetest`: `b11` is back at `world_bbox: [420.0, 0.0, 80.0, 440.0, 300.0, 480.0]` (`x 420-440`), refreshed `tests/reference/movetest/`, verified all 9 boards match `HEAD`'s `world_bbox`, `volume_mm3`, `stock_frame.origin`, and `stock_frame.sizes` (only post-H297 fields like `fillets`, `ties`, `broken_ties`, `planar_faces`, `Pad`, `level_paths` changed), and `compare_suites.py` reports `movetest same | 9 boards, 7 ops`.

Resolution: `TEST_YOUR_CODE_FAST.sh` passed (`QUICK 1360 passed, 0 failed` in 43.8 s, all 19 feature test suites passed); `movetest` passed and matches its refreshed reference (`b11` at `x 420-440`).
