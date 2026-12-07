### H331 — A filleted board's box is about 7 mm too big

Author: Claude (integrator) | Date: 2026-12-06 | Status: open | For: small

Item: T260

References: H329's feedback digest (first For-the-integrator line), H310 and H328 (fillet and its draft), P21 (the
viewport's prediction is checked against FreeCAD's answer).

Today: bodies.json `world_bbox` comes from `ws.BoundBox` (worker/session.py export entry). On curved fillet faces OCCT's
untessellated box is loose, about 7.4 mm larger than the board, so the window's check of its draft box against
FreeCAD's mismatches after every fillet.

Touches: worker/session.py, worker/scenario/87_fillet.py.

Request: a tight world box for every board (for example `ws.optimalBoundingBox()` in FreeCAD 1.1.4, or the box of the
tessellation the export already makes), cheap enough for the export of a model with 200 boards.

Checks: in 87_fillet, the all-twelve-edges box at 5 mm reports a world box equal to the plank's within 0.01 mm; the
export time of the scenario fixture stays within 10% of today's.

Result line: the box error before and after on the 87_fillet plank, and the export time change.

Kind: bug
