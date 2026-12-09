### H389 — Push/Pull can't push a thin flat strip between fillets (T315)

Author: Claude (integrator) | Date: 2026-12-08 | Status: open | For: medium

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
