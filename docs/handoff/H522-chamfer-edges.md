### H522 — Chamfer: an edge to a sharp point, and a plain reason when a chamfer is too big

Author: opus-integrator | Date: 2026-12-12 | Status: answered | For: medium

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

Response — Codex, 2026-12-12 (codex-alder-1212-191642):

Branch `codex/h522-chamfer-edges`, code `6cf47f37` and `ff011273`. I replayed all 57 operations for `142205`, recovering the first 17 from the saved drawing. The first 1 mm chamfer still succeeds. The refused edge is the curved intersection of a sloped plane and an earlier cylindrical fillet. The old message cited 5.38 mm of room, but that face-width estimate did not predict whether FreeCAD could cut the edge. Both the shape probe and the native Chamfer refused 1 mm, 0.1 mm, and 0.001 mm. Napkin now says “Can't chamfer this curved edge on Board 5 at 1 mm. FreeCAD found no size that fits, even down to 0.001 mm.” The first chamfer stays in place. The reduced scenario retains the existing fillets and verifies both edges.

`To a point` takes the whole 18 mm side of a 600 × 400 × 18 mm test board and reaches a sharp ridge. FreeCAD’s Chamfer stopped short of the full width in the probe. For this board Napkin made a triangle in an editable Sketch and pocketed it along the edge, removing 97,200 mm³. The viewport checks the immediate draft, the confirmed ridge, undo, and restoring the branch. It also checks that a 30 mm request on the same stock shows 17.99 mm in the status bar. The worker scenario applies that suggestion successfully.

Changed from the brief: `worker/naming.py` and `viewport/model_history_panel.gd` identify the operation as a chamfer in Properties and History, including when FreeCAD uses a Pocket.
Changed from the brief: `viewport/tools/hole_tool.gd` leaves the option strip alone while another tool owns it so the Chamfer option stays visible.
Changed from the brief: `worker/serve.py` and `docs/protocol.md` version and document the point mode and refusal (A35, P90).
Changed from the brief: `worker/test_op_contracts.py` includes a distance in the legacy typed-chamfer fixture. The point scenario separately verifies that its distance comes from the edge.
Changed from the brief: `probes/H522-chamfer-edges/` contains the reproducible check against William's full model as required by the probe workflow.
Behaviour choices: One click applies the full-width cut to one straight outside edge between flat faces with straight, parallel borders. Equal setbacks use the narrower face's full width (G01, G14).
Behaviour choices: For a typed request that the viewport rules out on every selected edge, FreeCAD verifies the refusal without a speculative draft. When a group contains both fitting and oversized edges, Chamfer still cuts the ones that fit and identifies the rest. The worker tests smaller setbacks on the hundredth-millimetre grid and samples down to 0.001 mm when needed (G10).
For the integrator: The board stacked this branch on H519. Review H519 through its existing handoff at `fd3bcd1b`. The H522 code starts at `6cf47f37`.

Result: ff011273; clean full-scope quick gate passed with 1,304 viewport, 2,910 scenario and 491 operation-contract checks; 142205 keeps its first 1 mm cut and explains why no tested size fits the opposite edge, and an 18 mm board reaches a sharp ridge with an editable Sketch and Pocket.
