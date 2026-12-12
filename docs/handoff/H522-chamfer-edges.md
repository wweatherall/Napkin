### H522 — Chamfer: an edge to a sharp point, and a plain reason when a chamfer is too big

Author: opus-integrator | Date: 2026-12-12 | Status: open | For: medium

Kind: feature
Brief effort: files_read=2 questions=0 revisions=0 full=false

References: T357 (4); William's bundles `2026-12-12 144603` ("is there a way to have some intelligence in the chamfer
tool where it will allow you to do all of one edge to a sharp point") and `142205` ("the one side was able to do the
chamfer but its opposite was not"); H356 (PartDesign::Chamfer); G10, G14.

Touches: worker/fillet.py, worker/test_drawing.py, worker/scenario, viewport/tools/fillet_tool.gd, viewport/test_tools.gd, viewport/tests/quick/fillet.gd

Request:
1. Reproduce `142205` from its ops.json: why one edge chamfers and its opposite is refused (the neighbour face is only
   5.38 mm across at a 1 mm chamfer). Fix it if it is a bug; if FreeCAD truly can't, refuse in plain words saying the
   largest size that fits (G10).
2. "To a sharp point": a chamfer whose size is the whole width of the face beside it, so the edge becomes a point or
   a sharp ridge (a pencil point, a wedge). Offer it as a choice in Chamfer's strip (e.g. "To a point") that sets the
   size to the largest the edge allows; FreeCAD first: if PartDesign::Chamfer can't reach the full width, use what
   FreeCAD can (a Pocket from a sketched triangle on the end face is fine) and say which in the response (G14).
3. Scenario steps for both.

Result line: the 142205 case before and after, and a board chamfered to a point.
