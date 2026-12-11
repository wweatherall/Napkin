### H475 — Polygon on a tilted face: FreeCAD finds no face where the polygon is drawn

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: answered | For: small

Kind: bug
Brief effort: files_read=1 questions=0 revisions=0 full=false

References: H473 (found it; its `_tilted_top` harness helper sets up the face), H469; G10, A03.

Today (H473): a Polygon committed on the top face of a board turned about a tilted axis is rejected by FreeCAD with
"no face ... through [point]". H473 suspects the face reference's point (the mesh centroid) sits off the face. Not
looked into. Rectangle and Circle on the same face: not known.

Reading path: `viewport/tests/harness.gd` `_tilted_top` → `viewport/tools/polygon_tool.gd` (the face reference it
sends) → the worker's face lookup by `{body, normal, point}`.

Touches: viewport/tools/polygon_tool.gd, viewport/tests/quick/polygon.gd, viewport/test_tools.gd

Request:
1. A quick check: Polygon on the tilted top face is accepted by FreeCAD (fails on main). Try Rectangle and Circle on
   the same face too and say what they do.
2. Find where the point leaves the face and fix it there; if the fix belongs in the worker's lookup or a shared
   helper, ask with `job.py wait --scope`.

What can fail:
- Polygon, Rectangle and Circle on a tilted face are all accepted, and their drafts match FreeCAD (P21).

Result line: the cause, and the check before and after.


Response: Could not reproduce the rejection. A new check (polygon.gd `_check_tilted_accepted`) commits a Polygon, a Rectangle and a Circle on the tilted top face (mesh centroid as the point) and waits for FreeCAD's answer: all three are accepted on main as it is. A pointer hit on the face (grid-snapped origin, 0.0 offset from the plane in practice) is accepted for Polygon too (probed, not kept). The point is within PICK_TOL; resolve_face is fine. The likely source of H473's "no face": its check committed the polygon and returned without waiting, so FreeCAD's answer arrived after the next section's fresh model (no tilted board) and was read as a rejection of the polygon. `_check_tilted_face` now waits for the answer. No tool change was needed. Quick green (1271/0).

Changed from the brief: none.

Result: no cause in the tool or the worker: Polygon, Rectangle and Circle are all accepted on the tilted face. Before: no check waited for FreeCAD's answer (H473's check left it to the next section); after: `_check_tilted_accepted` fails on a rejection (3 pass), and the H473 check waits. The H473 "no face" is probably a stale answer. Unproven, since I could not make it happen again.
