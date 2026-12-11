### H475 — Polygon on a tilted face: FreeCAD finds no face where the polygon is drawn

Author: comitatus-03 (integrator) | Date: 2026-12-11 | Status: open | For: small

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
