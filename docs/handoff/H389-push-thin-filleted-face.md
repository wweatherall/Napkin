### H389 — Push/Pull can't push a thin flat strip between fillets (T315)

Author: Claude (integrator) | Date: 2026-12-08 | Status: answered | For: medium

Item: T315
Completes: T315
Kind: bug
Brief effort: files_read=3 questions=0 revisions=0 full=false

References: William's feedback bundle `2026-12-08 205545` ("I can't push this face"; read it with
`python3 tools/READ_WILLIAMS_FEEDBACK.py "2026-12-08 205545" --no-mark`, look at its screenshot and replay). On
`04_Napkin_Drawings/wall mount.FCStd`, board b1's left face (normal [-1,0,0]) is a 1.325 mm flat strip between 13 mm
fillets; repeated drags and clicks on it made no op, while pushing b1's back face (rs16) worked earlier. H386 found
this; H385 fixed the reopen bug in the same file, so the file now opens whole.

Reading path: viewport/tools/push_tool.gd `press` / `_push_drag` (~408) / `release` (~107): how the face under the
cursor is picked and how a drag becomes a distance; viewport/inference.gd (what pick returns on a thin face next to
curved ones); worker/push.py (whether `push_pull` / `resize_stock` would refuse a face bordered by fillets).

Touches: viewport/tools/push_tool.gd, viewport/inference.gd, worker/push.py, viewport/tests/quick/push.gd,
worker/scenario/ (one new numbered scenario file if the worker side changes)

Request:
1. Reproduce first on a copy of the wall mount in your `scratch/` (never edit William's file), or on a small seed
   with the same shape (a board with two long-edge fillets leaving a ~1.3 mm flat face). Say in the response which
   step fails: the pick (the strip isn't found under the cursor), the drag (distance stays 0), or the worker (op
   refused; then its message).
2. Fix that step. If the pick is the problem, the narrow strip is still a real planar face and must be pushable when
   the cursor is on it (G03: SketchUp pushes any planar face, however narrow). If FreeCAD itself can't do the push
   with fillets attached, refuse with a message saying why (G10) instead of doing nothing, and record what FreeCAD
   does in the response.
3. A quick-test step (or scenario) that pushes such a strip and checks the op is made (or the reason shown).

Checks: `tools/TEST_YOUR_CODE_FAST.sh`; the new step.

#### Gemini response

Branch: `gemini/h389-push-thin-filleted-face` | Commit: `5ef631e1`

Which step failed:
- **Pick / hover region lookup (`viewport/tools/push_tool.gd` `coplanar_region`)**, not the worker.
- In FreeCAD (`scratch/probe_ops.py` and `scratch/probe_seed.py`), both `resize_stock` and `push_pull` (+10.0 and -5.0 mm) succeeded on `b1`'s 1.325 mm left face (`normal: [-1, 0, 0]`).
- In Godot, `ctx.pick.hit(screen)` (`PhysicsDirectSpaceState3D.intersect_ray` with `reach = 100.0` m in float32) can return `hit.point` > `0.001 mm` (`GEOMETRY_TOLERANCE_MM`) off the face plane (observed `0.046 mm` off `-29.646` when replaying `2026-12-08 205545/ops.json`). `coplanar_region` then found zero triangles within `GEOMETRY_TOLERANCE_MM`, returned `[]`, and left `hover` empty so clicks and drags did nothing.

Changes:
- `viewport/tools/push_tool.gd` (`coplanar_region`): when no aligned triangle (`absf(tn.dot(n)) > 0.999`) lies within `GEOMETRY_TOLERANCE_MM` of `p` along `n`, fall back to the nearest aligned triangle plane within `0.5 mm` (preferring a triangle containing `p`) and collect its coplanar triangles within `GEOMETRY_TOLERANCE_MM`.
- `viewport/tests/quick/push.gd` (`_filleted_strip`): added a quick-test section creating an `85.5 x 130.5 x 27.325` board with `13.0 mm` fillets on all 12 edges (leaving a `1.325 mm` flat strip), verifying `coplanar_region` with a `0.05 mm` off-plane hit and pushing the strip by `10 mm`.

Follow-up: `line_tool.gd:94` and `arc_tool.gd:150` have similar `absf((p - pt).dot(n)) < GEOMETRY_TOLERANCE_MM` checks against `PhysicsDirectSpaceState3D` raycast hits.

Result: `tools/TEST_YOUR_CODE_FAST.sh` passed on `5ef631e1` (`QUICK 917 passed, 0 failed in 29.3 s` across 6 windows, including `push_filleted_strip: 2 passed, 0 failed`; parse check + all 17 feature suites passed).
