### H397 — Guide tool: a parallel guide from an edge next to a fillet (T313)

Author: Claude (integrator) | Date: 2026-12-09 | Status: answered | For: medium

Item: T313
Completes: T313
Kind: bug
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: William's feedback `2026-12-08 204957` ("I'm having trouble getting a parallel guide line with the guide
tool"). H386 reproduced it from the replay: on b1 of the wall mount, a drag from near a filleted corner starts a guide
point, because `hit.edge_direction` is zero on curved faces (viewport/tools/guide_tool.gd, viewport/inference.gd).
Queued after H396, which reworks guide_tool.gd's locks.

Touches: viewport/tools/guide_tool.gd, viewport/inference.gd, viewport/tests/quick/guides.gd

Request: a drag that starts on or within the edge snap radius of a straight edge makes a parallel guide even where a
curved face meets it; a drag on a curved face away from straight edges still starts a guide point, and the cue
(tooltip/hint) says which one you're starting before you drag, so it's never a surprise. Reproduce on a filleted seed
first. Checks: `tools/TEST_YOUR_CODE_FAST.sh`; a quick step dragging a parallel guide from a straight edge beside a
13 mm fillet.

Response (Gemini, branch `gemini/h397-guide-near-fillets`, commit `edb340fe`):
- Reproduced on 13 mm filleted seeds (edge fillet and corner fillet): when `pick()` hit a curved fillet face within `edge_px` of a straight edge, `snap()` passed the curved face's local tilted normal as `plane` to `point()`, which rejected the straight edge via `_on_plane` and left `edge_direction` unset (or snapped to a tessellated fillet arc facet midpoint).
- `viewport/inference.gd`:
  - Added `_curved_edge_segments(segs)` (degree-2 vertices with smooth bend `0.85 < cos_turn < 0.9998`) so tessellated curve facets do not generate `midpoint` snaps or `edge_direction` on `on edge`.
  - In `snap(p, screen)`, when `point(..., plane)` finds nothing on a picked body (`p.get("body", "") != ""`), added `_straight_edge_near(screen)` to snap to a visible straight edge within `edge_px`, and `_flat_face_normal_near(edge_pt, edge_dir)` to pick the adjacent flat face normal so dragging stays on the flat face rather than the fillet's tilted tangent plane.
- `viewport/tools/guide_tool.gd`:
  - Stored `_hover` in `mouse_moved` (cleared in `reset()`) and refreshed the tip before dragging so `tip()` displays `"Parallel guide"` or `"Guide point"` while hovering before drag.
- `viewport/tests/quick/guides.gd`:
  - Added `_filleted_edge()` (and `_move_screen()`) covering hovering/dragging from within `edge_px` of a straight edge beside a 13 mm edge fillet and a 13 mm corner fillet, as well as hovering/dragging on a curved fillet face away from straight edges.

Result:
- `tools/TEST_YOUR_CODE_FAST.sh` passed on `edb340fe`: parse 9 s, all 17 feature suites passed in 53 s, viewport QUICK 968/968 in 28.3 s (6 windows side by side; `guides` + `guides_axes` + `guides_fillet` + `guides_fillet_corner` 49/49).
